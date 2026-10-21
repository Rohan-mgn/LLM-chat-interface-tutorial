"""Synthetic identities only: offline cryptography, isolation and governance."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import shutil
from contextlib import closing
import time
import unittest
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from review.security import keys,unlock,seal,open_envelope,canonical,digest,b64,parse,identifier,assets_valid
from review.store import Store
from review.protocol import DIMENSIONS,answer_metrics,PROTOCOL

PASSWORD=b'synthetic-test-only-passphrase'


class OfflineReviewSecurity(unittest.TestCase):
    def setUp(self):
        artifacts=Path(__file__).resolve().parent/'.artifacts'
        root=artifacts/('review-security-'+uuid4().hex);root.mkdir(parents=True)
        def cleanup():
            if root.resolve().parent!=artifacts.resolve():raise ValueError('Unsafe fixture cleanup')
            shutil.rmtree(root)
        self.addCleanup(cleanup)
        self.temp=type('FixturePath',(),{'name':str(root)})()
        self.owner,self.owner_private=keys(PASSWORD);self.owner_keys=unlock(self.owner_private,PASSWORD)
        self.store=Store(Path(self.temp.name)/'evaluation.sqlite3',self.owner,self.owner_keys['sign'])
        self.reviewers={}
        for name in ('synthetic_a','synthetic_b','synthetic_c'):
            public,private=keys(PASSWORD);self.reviewers[name]=(public,unlock(private,PASSWORD))
            self.store.enroll({'id':name,'public':public,'name':'SYNTHETIC TEST IDENTITY','qualifications':'Synthetic fixture; no actual human qualification',
                'independent':True,'implementation_involved':False,'test_development_involved':False,'conflicts':[],
                'owner_identity_checked':True,'engineering_qualified':True,'roles':['answer','drawing','adjudicator','exact_attestor'],'synthetic':True})
        self.material={'question':'What moves water?','answer':'The pump moves water.','citation_targets':{'source_a':'The pump moves water.'}}
        self.asset={'id':'source_a','media_type':'text/plain','sha256':digest(b'The pump moves water.'),'data':b64(b'The pump moves water.')}
        self.ev={'id':'synthetic_eval','track':'answer','candidate_hash':'a'*64,'model_settings_hash':'b'*64,
            'sources':{'source_a':self.asset['sha256']},'synthetic':True,'independent_curator_approval':False,'supported_classes':[],'drawing_types':[],
            'items':[{'id':'item_a','category':'direct_fact','answerable':True,'coverage_applicable':True,
                'source_ids':['source_a'],'material_hash':digest(canonical(self.material)),'scope':None}]}
        self.store.freeze(self.ev)

    def assignment(self,name='synthetic_a',role='answer',ident=None):
        assignment={'id':ident or name+'_assignment','evaluation_id':'synthetic_eval','reviewer_id':name,
                    'item_ids':['item_a'],'role':role,'expires_at':time.time()+3600,'supersedes':None}
        self.store.assign(assignment)
        envelope=self.store.package(assignment['id'],{'item_a':self.material},[self.asset])
        public,private=self.reviewers[name]
        payload=open_envelope(envelope,private['encrypt'],public,self.owner)
        return assignment,envelope,payload

    def submission(self,assignment,payload,score=5):
        review={'item_id':'item_a','scores':{k:score for k in DIMENSIONS},'direct_success':True,'complete_coverage':True,
            'refused':False,'appropriate_abstention':False,'all_material_claims_checked':True,'notes':'SYNTHETIC TEST',
            'claim_checks':[{'claim':'The pump moves water.','source_ids':['source_a'],'supported':True,'citation_supported':True}]}
        submission={'version':1,'kind':'submission','submission_id':uuid4().hex,'binding':self.store.binding(payload),
            'reviews':[review],'submitted_at':time.time(),'human_attestation':True}
        public,private=self.reviewers[assignment['reviewer_id']]
        return submission,seal(submission,private['sign'],public,self.owner)

    def test_encrypted_signed_roundtrip_and_no_private_key_in_package(self):
        assignment,envelope,payload=self.assignment()
        self.assertNotIn('moves water',canonical(envelope).decode())
        self.assertNotIn('PRIVATE KEY',canonical(payload).decode())
        _,submission=self.submission(assignment,payload)
        self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])
        self.assertEqual(self.store.status(self.ev['id'])['status'],'Pending')

    def test_ciphertext_and_signature_tampering_rejected(self):
        _,envelope,_=self.assignment();public,private=self.reviewers['synthetic_a']
        for field in ('ciphertext','signature','nonce'):
            bad=copy.deepcopy(envelope);bad[field]=('A' if bad[field][0]!='A' else 'B')+bad[field][1:]
            with self.subTest(field=field),self.assertRaises(Exception):open_envelope(bad,private['encrypt'],public,self.owner)

    def test_wrong_recipient_and_sender_rejected(self):
        _,envelope,_=self.assignment();public,private=self.reviewers['synthetic_b']
        with self.assertRaises(ValueError):open_envelope(envelope,private['encrypt'],public,self.owner)

    def test_replay_identical_is_idempotent_conflict_requires_correction(self):
        assignment,_,payload=self.assignment();_,submission=self.submission(assignment,payload)
        self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt']);before=len(self.store.events())
        self.assertEqual(self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt']),'identical_reimport')
        self.assertEqual(len(self.store.events()),before)
        _,changed=self.submission(assignment,payload,4)
        with self.assertRaisesRegex(ValueError,'Conflicting'):self.store.import_review(assignment['id'],changed,self.owner_keys['encrypt'])

    def test_revocation_blocks_import(self):
        assignment,_,payload=self.assignment();_,submission=self.submission(assignment,payload)
        self.store.append('revoked_reviewer','synthetic_a',{'reason':'synthetic revoked key'})
        with self.assertRaisesRegex(ValueError,'revoked'):self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])

    def test_expiry_blocks_import(self):
        from unittest.mock import patch
        assignment,_,payload=self.assignment();_,submission=self.submission(assignment,payload)
        with patch('review.store.time.time',return_value=assignment['expires_at']+1),self.assertRaisesRegex(ValueError,'Expired'):
            self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])

    def test_stale_source_or_candidate_is_rejected(self):
        assignment,_,payload=self.assignment();_,submission=self.submission(assignment,payload)
        self.store.append('invalidated_evaluation',self.ev['id'],{'reason':'Source revision changed'})
        with self.assertRaisesRegex(ValueError,'invalidated'):self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])

    def test_cross_file_material_not_exported(self):
        a={'id':'extra','evaluation_id':self.ev['id'],'reviewer_id':'synthetic_a','item_ids':['item_a'],'role':'answer','expires_at':time.time()+30,'supersedes':None}
        self.store.assign(a)
        with self.assertRaisesRegex(ValueError,'exactly assigned'):
            self.store.package('extra',{'item_a':self.material},[self.asset,{**self.asset,'id':'unrelated'}])

    def test_cross_file_review_citations_rejected(self):
        assignment,_,payload=self.assignment();submission,_=self.submission(assignment,payload)
        submission['reviews'][0]['claim_checks'][0]['source_ids']=['unrelated']
        public,private=self.reviewers['synthetic_a'];envelope=seal(submission,private['sign'],public,self.owner)
        with self.assertRaisesRegex(ValueError,'Cross-file'):self.store.import_review(assignment['id'],envelope,self.owner_keys['encrypt'])

    def test_assignment_binding_tampering_rejected_even_with_reviewer_signature(self):
        assignment,_,payload=self.assignment();submission,_=self.submission(assignment,payload)
        submission['binding']['evaluation']['candidate_hash']='c'*64
        public,private=self.reviewers['synthetic_a'];envelope=seal(submission,private['sign'],public,self.owner)
        with self.assertRaisesRegex(ValueError,'binding mismatch'):self.store.import_review(assignment['id'],envelope,self.owner_keys['encrypt'])

    def test_original_reviews_immutable(self):
        with closing(self.store.connect()) as db:
            with self.assertRaises(sqlite3.IntegrityError):db.execute('UPDATE events SET hash=?',('forged',))
            with self.assertRaises(sqlite3.IntegrityError):db.execute('DELETE FROM events')

    def test_concurrent_head_change_rejected(self):
        head=self.store.head();self.store.append('note','synthetic_note',{'reason':'changed'})
        with self.assertRaisesRegex(ValueError,'Concurrent'):self.store.append('note','stale',{},head)

    def test_two_primary_reviews_required_and_disagreement_needs_third(self):
        for name,score in [('synthetic_a',5),('synthetic_b',2)]:
            assignment,_,payload=self.assignment(name);_,submission=self.submission(assignment,payload,score)
            self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])
        self.assertEqual(self.store.reconciled(self.ev['id'])[1],['item_a'])
        assignment,_,payload=self.assignment('synthetic_c','adjudicator');self.assertIn('primary_reviews',payload)
        _,submission=self.submission(assignment,payload,4);self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])
        reviews,pending=self.store.reconciled(self.ev['id']);self.assertFalse(pending);self.assertEqual(reviews['item_a']['scores']['overall_usefulness'],4)
        self.assertEqual(len(self.store.primary_reviews(self.ev['id'])['item_a']),2)
        with self.assertRaisesRegex(ValueError,'prerequisites'):self.store.approve(self.ev['id'],'Synthetic must never approve')

    def test_primary_cannot_adjudicate_same_item(self):
        self.assignment()
        with self.assertRaisesRegex(ValueError,'cannot adjudicate'):self.assignment('synthetic_a','adjudicator','bad_adjudicator')

    def test_other_primary_does_not_see_first_submission(self):
        a,_,p=self.assignment();_,s=self.submission(a,p);self.store.import_review(a['id'],s,self.owner_keys['encrypt'])
        _,_,second=self.assignment('synthetic_b');self.assertNotIn('primary_reviews',second)

    def test_archives_paths_scripts_and_duplicate_json_are_rejected(self):
        for value in ('../secret','a/b','a\\b','C:secret'):
            with self.assertRaises(ValueError):identifier(value)
        with self.assertRaises((ValueError,UnicodeError)):parse(b'PK\x03\x04archive')
        with self.assertRaises(ValueError):parse(b'{"x":1,"x":2}')
        with self.assertRaises(ValueError):parse(b'{"x":NaN}')
        with self.assertRaises(ValueError):assets_valid([{**self.asset,'media_type':'text/html'}])
        with self.assertRaises(ValueError):assets_valid([self.asset]*65)

    def test_production_database_name_rejected(self):
        with self.assertRaisesRegex(ValueError,'separate'):Store(Path(self.temp.name)/'chat.db',self.owner)

    def test_signed_withdrawal_preserves_original_and_is_idempotent(self):
        assignment,_,payload=self.assignment();_,submission=self.submission(assignment,payload)
        self.store.import_review(assignment['id'],submission,self.owner_keys['encrypt'])
        original=self.store.latest('submission',assignment['id'])
        withdrawal={'version':1,'kind':'withdrawal','assignment_id':assignment['id'],
            'submission_hash':digest(canonical(submission)),'reason':'Synthetic withdrawal test','submitted_at':time.time()}
        public,private=self.reviewers['synthetic_a'];envelope=seal(withdrawal,private['sign'],public,self.owner)
        self.store.withdraw(assignment['id'],envelope,self.owner_keys['encrypt'])
        self.assertEqual(self.store.withdraw(assignment['id'],envelope,self.owner_keys['encrypt']),'identical_reimport')
        self.assertFalse(self.store.primary_reviews(self.ev['id']))
        self.assertEqual(self.store.latest('submission',assignment['id']),original)

    def test_same_signing_key_cannot_create_second_reviewer(self):
        reviewer=copy.deepcopy(self.store.latest('reviewer','synthetic_a'))
        reviewer['id']='synthetic_duplicate'
        reviewer['public']['encrypt']=self.reviewers['synthetic_b'][0]['encrypt']
        reviewer['public']['fingerprint']=digest(canonical({k:reviewer['public'][k] for k in ('sign','encrypt')}))
        with self.assertRaisesRegex(ValueError,'One key'):self.store.enroll(reviewer)

    def test_exponent_overflow_and_export_traversal_rejected(self):
        from review.security import evidence_file
        with self.assertRaises(ValueError):parse(b'{"value":1e9999}')
        with self.assertRaises(ValueError):evidence_file(Path(self.temp.name),'../outside.txt')
        bad=copy.deepcopy(self.ev);bad['id']='bad_boolean';bad['synthetic']='false'
        with self.assertRaisesRegex(ValueError,'booleans'):self.store.freeze(bad)

    def test_safety_violation_is_hard_failure_even_with_insufficient_sample(self):
        assignment,_,payload=self.assignment();submission,_=self.submission(assignment,payload)
        review=submission['reviews'][0];review['claim_checks'][0]['supported']=False
        result=answer_metrics(self.ev['items'],{'item_a':review})
        self.assertEqual(result['status'],'Failed');self.assertEqual(result['safety_violations'],1)

if __name__=='__main__':unittest.main()
