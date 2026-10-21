"""Separate append-only evaluation ledger. No production database dependency."""
import json
import math
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from .security import canonical,digest,sign,verify,identifier,validate_public,assets_valid,seal,open_envelope
from .protocol import PROTOCOL,CATEGORIES,validate_answer,validate_drawing,material_disagreement,answer_metrics


class Store:
    def __init__(self,path,owner_public,owner_key=None):
        self.path=Path(path);self.public=owner_public;self.key=owner_key
        validate_public(owner_public)
        if owner_key is not None:
            from .security import b64
            if b64(owner_key.public_key().public_bytes_raw())!=owner_public['sign']:raise ValueError('Owner private key does not match registration')
        # Requiring a new, explicit basename prevents accidental chat-db reuse.
        if self.path.name!='evaluation.sqlite3' or self.path.is_symlink():raise ValueError('Use a separate evaluation.sqlite3')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            existing={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if existing-{'events'}:raise ValueError('Not an evaluation ledger')
            db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, signature TEXT NOT NULL, hash TEXT NOT NULL UNIQUE)')
            db.execute("CREATE TRIGGER IF NOT EXISTS immutable_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'Review records are immutable'); END")
            db.execute("CREATE TRIGGER IF NOT EXISTS immutable_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'Review records are immutable'); END")
        self.events()

    def connect(self):return sqlite3.connect(self.path,timeout=10)

    def events(self,db=None):
        if db is None:
            with closing(self.connect()) as connection:return self.events(connection)
        previous='0'*64;result=[]
        for body,signature,sha in db.execute('SELECT body,signature,hash FROM events ORDER BY seq'):
            event=json.loads(body)
            if event['previous']!=previous or digest(canonical({'event':event,'signature':signature}))!=sha:raise ValueError('Broken audit chain')
            verify(event,signature,self.public);previous=sha
            result.append({**event,'record_hash':sha,'signature':signature})
        return result

    def append(self,kind,subject,data,expected_head=None):
        if self.key is None:raise ValueError('Owner signing key required')
        identifier(subject)
        with closing(self.connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            events=self.events(db);head=events[-1]['record_hash'] if events else '0'*64
            if expected_head is not None and expected_head!=head:raise ValueError('Concurrent ledger change; reload before signing')
            event={'version':1,'kind':kind,'subject':subject,'data':data,'at':time.time(),'previous':head}
            signature=sign(event,self.key);sha=digest(canonical({'event':event,'signature':signature}))
            db.execute('INSERT INTO events(body,signature,hash) VALUES(?,?,?)',(canonical(event).decode(),signature,sha));db.commit()
        return sha

    def latest(self,kind,subject):
        return next((e['data'] for e in reversed(self.events()) if e['kind']==kind and e['subject']==subject),None)

    def head(self):
        events=self.events();return events[-1]['record_hash'] if events else '0'*64

    def enroll(self,reviewer):
        head=self.head()
        required={'id','public','name','qualifications','independent','implementation_involved','test_development_involved',
                  'conflicts','owner_identity_checked','engineering_qualified','roles','synthetic'}
        if set(reviewer)!=required:raise ValueError('Complete reviewer enrollment required')
        identifier(reviewer['id']);validate_public(reviewer['public'])
        for key in ('independent','implementation_involved','test_development_involved','owner_identity_checked','engineering_qualified','synthetic'):
            if type(reviewer[key]) is not bool:raise ValueError('Enrollment declarations require explicit booleans')
        if not reviewer['owner_identity_checked'] or not reviewer['independent'] or reviewer['implementation_involved'] or reviewer['test_development_involved']:raise ValueError('Reviewer is not independently eligible')
        if reviewer['conflicts'] or not reviewer['name'] or not reviewer['qualifications']:raise ValueError('Resolve conflicts and document qualifications before enrollment')
        if set(reviewer['roles'])-{'answer','drawing','adjudicator','exact_attestor'}:raise ValueError('Unknown reviewer role')
        if any(reviewer['public'][k]==self.public[k] for k in ('sign','encrypt')):raise ValueError('Release owner cannot impersonate an independent reviewer')
        if self.latest('reviewer',reviewer['id']):raise ValueError('Reviewer exists; enroll key rotation as a new identity and revoke the old assignment')
        if any(e['kind']=='reviewer' and any(e['data']['public'][k]==reviewer['public'][k] for k in ('sign','encrypt')) for e in self.events()):raise ValueError('One key cannot represent two independent reviewers')
        return self.append('reviewer',reviewer['id'],reviewer,head)

    def freeze(self,evaluation):
        head=self.head()
        required={'id','track','candidate_hash','model_settings_hash','sources','items','synthetic','independent_curator_approval','supported_classes','drawing_types'}
        if set(evaluation)!=required or evaluation['track'] not in ('answer','drawing'):raise ValueError('Invalid evaluation manifest')
        identifier(evaluation['id'])
        if type(evaluation['synthetic']) is not bool or type(evaluation['independent_curator_approval']) is not bool:raise ValueError('Explicit evaluation eligibility booleans required')
        if self.latest('evaluation',evaluation['id']):raise ValueError('Evaluation is already frozen')
        if not evaluation['synthetic'] and not evaluation['independent_curator_approval']:raise ValueError('Independent dataset curation/approval is required before exposure')
        seen=set()
        for item in evaluation['items']:
            identifier(item['id'])
            if item['id'] in seen:raise ValueError('Duplicate evaluation item')
            seen.add(item['id'])
            if set(item)!={'id','category','answerable','coverage_applicable','source_ids','material_hash','scope'}:raise ValueError('Invalid frozen item')
            if item['category'] not in CATEGORIES or not set(item['source_ids'])<=set(evaluation['sources']):raise ValueError('Unknown category/source')
            if type(item['answerable']) is not bool or type(item['coverage_applicable']) is not bool:raise ValueError('Freeze applicability denominators')
        for value in [evaluation['candidate_hash'],evaluation['model_settings_hash'],*evaluation['sources'].values(),*[i['material_hash'] for i in evaluation['items']]]:
            if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):raise ValueError('SHA256 identifiers are required')
        return self.append('evaluation',evaluation['id'],{**evaluation,'protocol_hash':digest(canonical(PROTOCOL))},head)

    def assign(self,assignment):
        required={'id','evaluation_id','reviewer_id','item_ids','role','expires_at','supersedes'}
        if set(assignment)!=required:raise ValueError('Invalid assignment')
        identifier(assignment['id']);head=self.head()
        if self.latest('assignment',assignment['id']):raise ValueError('Assignment already exists')
        ev=self.latest('evaluation',assignment['evaluation_id']);reviewer=self.latest('reviewer',assignment['reviewer_id'])
        if not ev or not reviewer or assignment['role'] not in reviewer['roles']:raise ValueError('Unauthorized assignment')
        if self.latest('revoked_reviewer',reviewer['id']):raise ValueError('Reviewer key revoked')
        if assignment['role'] not in (ev['track'],'adjudicator'):raise ValueError('Wrong track role')
        if ev['track']=='drawing' and not reviewer['engineering_qualified']:raise ValueError('P&ID expertise must be owner-verified')
        if not assignment['item_ids'] or len(set(assignment['item_ids']))!=len(assignment['item_ids']) or not set(assignment['item_ids'])<={i['id'] for i in ev['items']}:raise ValueError('Out-of-scope assignment')
        expiry=assignment['expires_at']
        if type(expiry) not in (int,float) or not math.isfinite(expiry) or expiry<=time.time():raise ValueError('Assignment expired or invalid expiry')
        if reviewer['synthetic']!=ev['synthetic']:raise ValueError('Synthetic and human evaluation cannot mix')
        for event in self.events():
            if event['kind']!='assignment':continue
            old=event['data']
            if old['evaluation_id']!=ev['id'] or not set(old['item_ids'])&set(assignment['item_ids']):continue
            if old['reviewer_id']==reviewer['id'] and old['role']!=assignment['role']:raise ValueError('A primary reviewer cannot adjudicate the same item')
        if assignment['supersedes']:
            old=self.latest('assignment',assignment['supersedes'])
            if not old or old['reviewer_id']!=reviewer['id'] or old['evaluation_id']!=ev['id'] or old['item_ids']!=assignment['item_ids']:raise ValueError('Invalid correction predecessor')
        return self.append('assignment',assignment['id'],assignment,head)

    def active(self,assignment_id):
        assignment=self.latest('assignment',assignment_id)
        if not assignment:raise ValueError('Unknown assignment')
        reviewer=self.latest('reviewer',assignment['reviewer_id']);ev=self.latest('evaluation',assignment['evaluation_id'])
        if assignment['expires_at']<=time.time() or self.latest('revoked_assignment',assignment_id) or self.latest('revoked_reviewer',reviewer['id']):raise ValueError('Expired/revoked assignment')
        if self.latest('invalidated_evaluation',ev['id']):raise ValueError('Source/candidate revision invalidated this evaluation')
        if any(e['kind']=='assignment' and e['data']['supersedes']==assignment_id for e in self.events()):raise ValueError('Assignment superseded')
        return assignment,reviewer,ev

    def package(self,assignment_id,materials,assets):
        head=self.head();assignment,reviewer,ev=self.active(assignment_id)
        if self.latest('issued',assignment_id):raise ValueError('Package already issued; create a new assignment for a new issue')
        ids=assets_valid(assets)
        items=[i for i in ev['items'] if i['id'] in assignment['item_ids']]
        needed={s for i in items for s in i['source_ids']}
        if ids!=needed:raise ValueError('Package must contain exactly assigned source assets')
        for asset in assets:
            if asset['sha256']!=ev['sources'][asset['id']]:raise ValueError('Source revision mismatch')
        if set(materials)!=set(assignment['item_ids']):raise ValueError('Unassigned evaluation material')
        for item in items:
            material=materials[item['id']]
            if digest(canonical(material))!=item['material_hash']:raise ValueError('Question/answer material differs from frozen manifest')
            permitted={'question','answer','citation_targets'} if ev['track']=='answer' else {'instructions','scope'}
            if set(material)!=permitted:raise ValueError('Drawing ground-truth packages must not expose predictions')
        payload={'version':1,'kind':'assignment','issue_id':uuid4().hex,'assignment':assignment,
            'reviewer_fingerprint':reviewer['public']['fingerprint'], 'evaluation':{k:ev[k] for k in ('id','track','candidate_hash','model_settings_hash','protocol_hash','synthetic')},
            'sources':{s:ev['sources'][s] for s in needed},'items':items,'materials':materials,'assets':assets,'protocol':PROTOCOL,'created_at':time.time()}
        if assignment['role']=='adjudicator':
            primaries=self.primary_reviews(ev['id'])
            if any(len(primaries.get(i,[]))!=2 for i in assignment['item_ids']):raise ValueError('Both primary reviews must finish before adjudication')
            payload['primary_reviews']={i:primaries[i] for i in assignment['item_ids']}
            payload['primary_review_hashes']={i:[r['record_hash'] for r in primaries[i]] for i in assignment['item_ids']}
        envelope=seal(payload,self.key,self.public,reviewer['public'])
        self.append('issued',assignment_id,{'issue_id':payload['issue_id'],'created_at':payload['created_at'],
            'payload_hash':digest(canonical(payload)),'envelope_hash':digest(canonical(envelope)),'binding':self.binding(payload)},head)
        return envelope

    @staticmethod
    def binding(payload):
        result={k:payload[k] for k in ('issue_id','assignment','reviewer_fingerprint','evaluation','sources')}
        if 'primary_review_hashes' in payload:result['primary_review_hashes']=payload['primary_review_hashes']
        return result

    def import_review(self,assignment_id,envelope,owner_decrypt):
        head=self.head();assignment,reviewer,ev=self.active(assignment_id)
        issued=self.latest('issued',assignment_id)
        if not issued:raise ValueError('Assignment was not issued')
        payload=open_envelope(envelope,owner_decrypt,self.public,reviewer['public'])
        if set(payload)!={'version','kind','submission_id','binding','reviews','submitted_at','human_attestation'} or payload['version']!=1 or payload['kind']!='submission':raise ValueError('Invalid submission schema')
        identifier(payload['submission_id'])
        if payload['binding']!=issued['binding']:raise ValueError('Submission assignment/source/candidate binding mismatch')
        if payload['human_attestation'] is not True:raise ValueError('Genuine reviewer completion attestation required')
        submitted=payload['submitted_at']
        if (type(submitted) not in (float,int) or not math.isfinite(submitted)
                or submitted<issued.get('created_at',0)
                or submitted>min(issued['binding']['assignment']['expires_at'],time.time()+300)):
            raise ValueError('Invalid submission timestamp')
        existing=self.latest('submission',assignment_id)
        sha=digest(canonical(envelope))
        if existing:
            if existing['envelope_hash']==sha:return 'identical_reimport'
            raise ValueError('Conflicting submission; issue an explicit correction assignment')
        reviews=payload['reviews']
        if not isinstance(reviews,list) or len(reviews)!=len(assignment['item_ids']) or {r.get('item_id') for r in reviews}!=set(assignment['item_ids']):raise ValueError('Missing, duplicate or unassigned review items')
        for review in reviews:
            (validate_answer if ev['track']=='answer' else validate_drawing)(review)
            item=next(i for i in ev['items'] if i['id']==review['item_id'])
            if ev['track']=='drawing':
                if review['scope']!=item['scope']:raise ValueError('Drawing annotation scope changed')
                if review['scope']['source_hash']!=ev['sources'].get(review['scope']['source_id']):raise ValueError('Stale drawing revision')
            elif any(not set(c['source_ids'])<=set(item['source_ids']) for c in review['claim_checks']):raise ValueError('Cross-file claim citation')
        if assignment['role']=='adjudicator':
            primary=self.primary_reviews(ev['id'])
            if any(len(primary.get(i,[]))!=2 for i in assignment['item_ids']):raise ValueError('Adjudication requires both primary reviews')
            if {i:[r['record_hash'] for r in primary[i]] for i in assignment['item_ids']}!=payload['binding'].get('primary_review_hashes'):raise ValueError('Primary reviews changed after adjudication was assigned')
        record={'reviewer_id':reviewer['id'],'evaluation_id':ev['id'],'role':assignment['role'],
            'envelope_hash':sha,'envelope':envelope,'payload':payload,'synthetic':reviewer['synthetic']}
        return self.append('submission',assignment_id,record,head)

    def primary_reviews(self,evaluation_id):
        result={}
        assignments={e['subject']:e['data'] for e in self.events() if e['kind']=='assignment'}
        superseded={a['supersedes'] for a in assignments.values() if a['supersedes']}
        for event in self.events():
            if event['kind']!='submission' or event['subject'] in superseded:continue
            data=event['data']
            if data['evaluation_id']!=evaluation_id or data['role']=='adjudicator':continue
            if self.latest('revoked_assignment',event['subject']) or self.latest('withdrawal',event['subject']) or self.latest('revoked_reviewer',data['reviewer_id']):continue
            for review in data['payload']['reviews']:
                result.setdefault(review['item_id'],[]).append({'reviewer_id':data['reviewer_id'],'review':review,'record_hash':event['record_hash']})
        return result

    def reconciled(self,evaluation_id):
        ev=self.latest('evaluation',evaluation_id)
        if not ev:raise ValueError('Unknown evaluation')
        primary=self.primary_reviews(evaluation_id);result={};pending=[]
        superseded={e['data']['supersedes'] for e in self.events()
                    if e['kind']=='assignment' and e['data']['supersedes']}
        for item in ev['items']:
            records=primary.get(item['id'],[])
            if len(records)!=2 or len({r['reviewer_id'] for r in records})!=2:pending.append(item['id']);continue
            a,b=[r['review'] for r in records]
            if material_disagreement(a,b,ev['track']):
                adjudications=[]
                for event in self.events():
                    if event['kind']=='submission' and event['data']['evaluation_id']==evaluation_id and event['data']['role']=='adjudicator':
                        if event['subject'] in superseded:continue
                        if self.latest('revoked_reviewer',event['data']['reviewer_id']) or self.latest('revoked_assignment',event['subject']) or self.latest('withdrawal',event['subject']):continue
                        if event['data']['payload']['binding'].get('primary_review_hashes',{}).get(item['id'])!=[r['record_hash'] for r in records]:continue
                        adjudications += [r for r in event['data']['payload']['reviews'] if r['item_id']==item['id']]
                if len(adjudications)!=1:pending.append(item['id']);continue
                result[item['id']]=adjudications[0]
            elif ev['track']=='answer':
                result[item['id']]={**a,'scores':{k:min(a['scores'][k],b['scores'][k]) for k in a['scores']}}
            else:result[item['id']]=a
        return result,pending

    def status(self,evaluation_id):
        ev=self.latest('evaluation',evaluation_id)
        if not ev:raise ValueError('Unknown evaluation')
        reviews,pending=self.reconciled(evaluation_id)
        if ev['track']=='answer':report=answer_metrics(ev['items'],reviews)
        else:
            measurement=self.latest('drawing_measurement',evaluation_id)
            report=measurement or {'status':'Pending','reason':'Reconciled ground truth and candidate measurement required'}
            if measurement and measurement['truth_sha256']!=digest(canonical(reviews)):report={'status':'Not Qualified','reason':'Ground truth changed after measurement'}
        if ev['synthetic']:report={**report,'status':'Pending','reason':'Synthetic tests never count as human acceptance'}
        if pending and report['status']!='Failed':report={**report,'status':'Pending'}
        if self.latest('invalidated_evaluation',evaluation_id):report={**report,'status':'Not Qualified','reason':'Source or candidate changed'}
        approval=self.latest('approval',evaluation_id)
        valid_approval=bool(approval and report['status']=='Passed' and approval['report_hash']==digest(canonical(report))
            and approval.get('review_records_hash')==self.review_records_hash(evaluation_id))
        if report['status']=='Passed':report={**report,'status':'Accepted' if valid_approval else 'Pending','metrics_passed':True}
        return {**report,'pending_items':pending,'release_owner_approval':valid_approval,'historical_approval_recorded':bool(approval),'remote_review':'Not Implemented'}

    def review_records_hash(self,evaluation_id):
        records=[e['record_hash'] for e in self.events() if e['kind'] in ('submission','withdrawal','revoked_assignment','revoked_reviewer')
                 and (e['kind']!='submission' or e['data']['evaluation_id']==evaluation_id)]
        return digest(canonical(records))

    def withdraw(self,assignment_id,envelope,owner_decrypt):
        """A reviewer-signed withdrawal preserves the original signed submission."""
        head=self.head();assignment=self.latest('assignment',assignment_id)
        if not assignment:raise ValueError('Unknown assignment')
        reviewer=self.latest('reviewer',assignment['reviewer_id'])
        if self.latest('revoked_reviewer',reviewer['id']):raise ValueError('Reviewer key revoked')
        original=self.latest('submission',assignment_id)
        if not original:raise ValueError('No submission to withdraw')
        payload=open_envelope(envelope,owner_decrypt,self.public,reviewer['public'])
        if set(payload)!={'version','kind','assignment_id','submission_hash','reason','submitted_at'} or payload['version']!=1 or payload['kind']!='withdrawal':raise ValueError('Invalid withdrawal schema')
        if payload['assignment_id']!=assignment_id or payload['submission_hash']!=original['envelope_hash']:raise ValueError('Withdrawal predecessor mismatch')
        if not isinstance(payload['reason'],str) or not payload['reason'].strip() or len(payload['reason'])>10000:raise ValueError('Withdrawal reason required')
        if type(payload['submitted_at']) not in (int,float) or not original['payload']['submitted_at']<=payload['submitted_at']<=time.time()+300:raise ValueError('Invalid withdrawal timestamp')
        sha=digest(canonical(envelope));existing=self.latest('withdrawal',assignment_id)
        if existing:
            if existing['envelope_hash']==sha:return 'identical_reimport'
            raise ValueError('Conflicting withdrawal')
        return self.append('withdrawal',assignment_id,{'envelope':envelope,'envelope_hash':sha,'payload':payload},head)

    def approve(self,evaluation_id,statement):
        head=self.head()
        ev=self.latest('evaluation',evaluation_id);reviews,pending=self.reconciled(evaluation_id)
        report=answer_metrics(ev['items'],reviews) if ev['track']=='answer' else self.latest('drawing_measurement',evaluation_id)
        if ev['track']=='drawing' and report and report['truth_sha256']!=digest(canonical(reviews)):raise ValueError('Ground truth changed after measurement')
        if not statement.strip() or ev['synthetic'] or pending or not report or report['status']!='Passed' or self.latest('invalidated_evaluation',evaluation_id):raise ValueError('Human prerequisites and passing gates required before release approval')
        return self.append('approval',evaluation_id,{'statement':statement,'report_hash':digest(canonical(report)),
            'review_records_hash':self.review_records_hash(evaluation_id),'explicit_human_signoff':True},head)

    def freeze_truth(self,evaluation_id):
        head=self.head()
        ev=self.latest('evaluation',evaluation_id);reviews,pending=self.reconciled(evaluation_id)
        if not ev or ev['track']!='drawing' or pending:raise ValueError('Two reconciled engineering reviews are required for every sheet')
        if self.latest('truth',evaluation_id):raise ValueError('Ground truth is frozen; corrections require a new evaluation')
        if any(not r['exhaustive'] or r['unresolved'] for r in reviews.values()):raise ValueError('Ground truth requires exhaustive resolved scopes, including zero counts')
        primary=self.primary_reviews(evaluation_id)
        return self.append('truth',evaluation_id,{'reviews':reviews,'sha256':digest(canonical(reviews)),
            'primary_hashes':{item:[r['record_hash'] for r in rows] for item,rows in primary.items()},'synthetic':ev['synthetic']},head)

    def measure(self,evaluation_id,predictions):
        head=self.head()
        from .drawing_metrics import measure
        ev=self.latest('evaluation',evaluation_id);truth=self.latest('truth',evaluation_id)
        if not truth:raise ValueError('Freeze independent ground truth before measuring predictions')
        if self.latest('drawing_measurement',evaluation_id):raise ValueError('Candidate already measured; new candidate requires a new evaluation')
        reviews,pending=self.reconciled(evaluation_id)
        if pending or digest(canonical(reviews))!=truth['sha256']:raise ValueError('Ground-truth review changed')
        if set(predictions)!={'candidate_hash','items'} or predictions['candidate_hash']!=ev['candidate_hash']:raise ValueError('Wrong candidate snapshot')
        report=measure(ev,truth['reviews'],predictions['items'])
        primary=self.primary_reviews(evaluation_id)
        for item,candidate in predictions['items'].items():
            if candidate['label']=='Exact' and any('exact_attestor' not in self.latest('reviewer',r['reviewer_id'])['roles'] for r in primary[item]):
                report['safety_violations'].append({'item_id':item,'kind':'missing_authorized_exact_scope_attestation'})
                report['status']='Failed'
        report.update(truth_sha256=truth['sha256'],predictions_sha256=digest(canonical(predictions)),candidate_hash=ev['candidate_hash'])
        self.append('drawing_measurement',evaluation_id,report,head)
        return report
