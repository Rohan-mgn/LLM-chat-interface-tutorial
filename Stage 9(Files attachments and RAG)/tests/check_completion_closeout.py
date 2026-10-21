"""Adversarial closeout cases; all identities, keys and evidence are synthetic."""
import asyncio
import sys
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from RAG.grounding import deterministic
from RAG.claim_gate import review_draft, release_answer
from RAG.evidence_contract import direct_fact, source_synthesis
from review.security import seal
import check_review_security as fixtures


class ReleaseBoundaries(unittest.TestCase):
    def test_labeled_date_handles_pdf_tabs_and_hyphenated_request(self):
        sid = 'SOURCE_' + 'a' * 24
        source = {'id': sid, 'file_id': 'f', 'text': 'Revision History\n2022-07-20:\tFirst\tRelease',
                  'metadata': {}, 'fingerprint': 'f' * 64}
        question = 'What is the first early-release date stated in the book?'
        fact = direct_fact(question, {sid: source})
        self.assertEqual(fact['text'], 'First Release: 2022-07-20.')
        result={'sources':[source],'debug':{'research':{'coverage':{'partial':True,'missing_files':[],
            'subquestions':[{'question':question,'source_ids':[]}]}}}}
        with patch('RAG.claim_gate.authoritative', return_value={sid: source}):
            answer = release_answer(None, 1, fact['text'] + f' [{sid}]',
                                    result, question)
        self.assertEqual(answer, fact['text'] + f' [{sid}]')
        self.assertIn('answer_coverage_reconciliation',result['debug'])
        self.assertIsNone(direct_fact(question,{sid:source},['f','other_requested_document']))
        source['text'] += '\n2023-01-01: First Release'
        self.assertIsNone(direct_fact(question, {sid: source}))

    def test_comparison_recovery_prioritizes_each_requested_definition(self):
        sid = 'SOURCE_' + 'a' * 24
        text = ('Local, cohort, and global explanations cover different scopes. '
                'A local explanation seeks understanding for a single prediction. '
                'A global explanation provides information about all predictions. '
                'Cohort explanations lie between local and global scopes. '
                'On novel data local explanations may contradict global explanations.')
        facts = source_synthesis('Contrast local, cohort and global explanations on novel data.',
                                 {sid: {'id': sid, 'text': text}}, maximum=6)
        self.assertEqual([f['text'] for f in facts[:3]], [
            'A local explanation seeks understanding for a single prediction.',
            'A global explanation provides information about all predictions.',
            'Cohort explanations lie between local and global scopes.'])
        self.assertTrue(any('may contradict' in f['text'] for f in facts))

    def test_one_explicit_fact_does_not_replace_multiple_subquestions(self):
        source = {'file_id': 'f', 'text': 'Authors: Alex Example\n2022-07-20: First Release'}
        self.assertIsNone(direct_fact('Who wrote the book and what is its first release date?', {'s': source}))

    def test_exact_tool_data_is_literal_but_provenance_is_still_checked(self):
        body = '~~~json\n{"text":"Literal [SOURCE_fake] and [S1]"}\n~~~'
        result = {'direct': body, 'sources': [], 'tools': [
            {'file_id': 'f', 'fingerprint': 'current', 'operation': 'get_section'}]}
        docs = Mock()
        docs.row.return_value = {'sha256': 'current'}
        self.assertEqual(deterministic(docs, 1, body, result), [])
        docs.row.return_value = {'sha256': 'replaced'}
        self.assertEqual([f['kind'] for f in deterministic(docs, 1, body, result)], ['tool_provenance'])

    def test_generated_fence_cannot_hide_forged_citation(self):
        text = '~~~json\n{"claim":"Unsupported [SOURCE_fake]"}\n~~~'
        self.assertEqual(deterministic(Mock(), 1, text, {'sources': [], 'tools': []})[0]['kind'], 'citation')

    def test_direct_output_cannot_append_a_forged_citation(self):
        direct = '~~~json\n{"text":"Literal text"}\n~~~'
        result = {'direct': direct, 'sources': [], 'tools': []}
        self.assertTrue(deterministic(Mock(), 1, direct + '\nClaim [SOURCE_fake]', result))

    def test_semantic_approval_cannot_change_identifier(self):
        sid = 'SOURCE_' + 'a' * 24
        body, quote = 'PUMP_B transfers water.', 'PUMP_A moves water.'
        source = {'id': sid, 'file_id': 'f', 'text': quote, 'metadata': {}}
        provider = Mock()
        provider.structured = AsyncMock(return_value={'unsupported': False, 'findings': [], 'claims': [
            {'claim': body, 'source_id': sid, 'quote': quote, 'status': 'supported', 'replacement': ''}]})
        result = {'sources': [source], 'debug': {}}
        with patch.dict('os.environ', {'RAG_CLAIM_REVIEW': 'always'}), \
             patch('RAG.claim_gate.authoritative', return_value={sid: source}), \
             patch('RAG.evidence_release.validate_job'):
            asyncio.run(review_draft(provider, None, {'conversation_id': 1, 'queue': asyncio.Queue()},
                                     f'{body} [{sid}]', result, 'What moves water?'))
            source['fingerprint'] = 'f' * 64
            answer = release_answer(None, 1, f'{body} [{sid}]', result, 'What moves water?')
        self.assertFalse(result['debug'].get('semantic_claims'))
        self.assertNotIn('PUMP_B', answer)
        self.assertIn('PUMP', answer)


class VerificationDeadline(unittest.TestCase):
    import check_rag as app_fixtures
    setUp = app_fixtures.Checks.setUp
    tearDown = app_fixtures.Checks.tearDown
    upload = app_fixtures.Checks.upload
    send = app_fixtures.Checks.send
    rows = app_fixtures.Checks.rows

    def test_expired_verification_releases_and_saves_no_answer(self):
        file = self.upload()
        original = self.app.review
        async def expire(provider, docs, job, text, result):
            notice = await original(provider, docs, job, text, result)
            job['document_deadline'] = asyncio.get_running_loop().time() - 1
            return notice
        with patch.object(self.app, 'review', expire):
            events = self.send(use_files=True, file_ids=[file['id']])
        self.assertEqual(events[-1]['status'], 'error')
        self.assertFalse([e for e in events if e['type'] == 'delta'])
        self.assertEqual(self.rows()[-1]['content'], '')


class ReviewCorrections(unittest.TestCase):
    setUp = fixtures.OfflineReviewSecurity.setUp
    assignment = fixtures.OfflineReviewSecurity.assignment
    submission = fixtures.OfflineReviewSecurity.submission

    def test_submission_timestamp_must_follow_issue_and_not_be_boolean(self):
        assignment, _, payload = self.assignment()
        submission, _ = self.submission(assignment, payload)
        public, private = self.reviewers['synthetic_a']
        for submitted in (True, payload['created_at'] - 1):
            submission['submitted_at'] = submitted
            envelope = seal(submission, private['sign'], public, self.owner)
            with self.subTest(submitted=submitted), self.assertRaisesRegex(ValueError, 'timestamp'):
                self.store.import_review(assignment['id'], envelope, self.owner_keys['encrypt'])

    def test_nonfinite_expiry_cannot_create_assignment(self):
        for expiry in (float('nan'), float('inf'), True):
            assignment = {'id': 'invalid_expiry', 'evaluation_id': self.ev['id'],
                'reviewer_id': 'synthetic_a', 'item_ids': ['item_a'], 'role': 'answer',
                'expires_at': expiry, 'supersedes': None}
            with self.subTest(expiry=expiry), self.assertRaises(ValueError):
                self.store.assign(assignment)

    def test_adjudication_correction_supersedes_without_erasing_original(self):
        for name, score in [('synthetic_a', 5), ('synthetic_b', 2)]:
            a, _, p = self.assignment(name)
            _, submission = self.submission(a, p, score)
            self.store.import_review(a['id'], submission, self.owner_keys['encrypt'])
        original, _, payload = self.assignment('synthetic_c', 'adjudicator')
        _, submission = self.submission(original, payload, 4)
        self.store.import_review(original['id'], submission, self.owner_keys['encrypt'])
        correction = {**original, 'id': 'corrected_adjudication', 'supersedes': original['id']}
        self.store.assign(correction)
        # A superseded decision must not continue counting while its correction is pending.
        self.assertEqual(self.store.reconciled(self.ev['id'])[1], ['item_a'])
        envelope = self.store.package(correction['id'], {'item_a': self.material}, [self.asset])
        from review.security import open_envelope
        public, private = self.reviewers['synthetic_c']
        payload = open_envelope(envelope, private['encrypt'], public, self.owner)
        _, submission = self.submission(correction, payload, 5)
        self.store.import_review(correction['id'], submission, self.owner_keys['encrypt'])
        reviews, pending = self.store.reconciled(self.ev['id'])
        self.assertFalse(pending)
        self.assertEqual(reviews['item_a']['scores']['overall_usefulness'], 5)
        self.assertIsNotNone(self.store.latest('submission', original['id']))


if __name__ == '__main__':
    unittest.main()
