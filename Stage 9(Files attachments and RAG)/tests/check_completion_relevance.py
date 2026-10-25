"""Development checks for relevance, bounded QA recovery, and narrow abstention."""
import json
import unittest
from contextlib import closing
from unittest.mock import AsyncMock, patch
import check_rag as fixtures
from check_completion_quality import release


class RecoveryRelevance(unittest.TestCase):
    def test_scoped_followup_prioritizes_exact_subject_without_a_refusal(self):
        answer, _ = release('Security clauses require two guards. Return clauses require November delivery.',
            'Loan policy: Security clauses require two guards. [S1]',
            'What about the security clauses?')
        self.assertIn('Security clauses require two guards.', answer)
        self.assertNotIn('November', answer)

    def test_scoped_followup_recovers_requested_clause_after_unasked_refusal(self):
        answer, result = release('Security clauses require two guards. Return clauses require November delivery.',
            "I couldn't verify additional information about the return clauses.",
            'What about the security clauses?')
        self.assertIn('Security clauses require two guards.', answer)
        self.assertNotIn('November', answer)
        self.assertFalse(result['debug']['claim_gate']['abstained'])

    def test_scoped_followup_does_not_substitute_another_clause(self):
        answer, result = release('Security clauses require two guards. Return clauses require November delivery.',
            'The cancellation clauses are not specified.', 'What about the cancellation clauses?')
        self.assertNotIn('two guards', answer)
        self.assertNotIn('November', answer)
        self.assertTrue(result['debug']['claim_gate']['abstained'])

    def test_scoped_followup_recovery_preserves_complete_condition(self):
        answer, _ = release('Security clauses require two guards only during loading.',
            "I couldn't find the clause.", 'What about the security clauses?')
        self.assertIn('Security clauses require two guards only during loading.', answer)

    def test_literal_quoted_answer_survives_a_false_refusal(self):
        answer, result = release('The archive is underground. Access requires a copper token.',
            'The token is not explicitly stated. However, it is mentioned that "Access requires a copper token."',
            'What token is required to access the archive?')
        self.assertIn('Access requires a copper token.', answer)
        self.assertNotIn('underground', answer)
        self.assertFalse(result['debug']['claim_gate']['abstained'])

    def test_quoted_frame_cannot_drop_condition_or_redirect_citation(self):
        for text, draft in (
            ('Access requires a token only after approval.', 'However, it is mentioned that "Access requires a token." [S1]'),
            ('Access requires a token.', 'However, it is mentioned that "Access requires a token." [SOURCE_'+('b'*24)+']')):
            with self.subTest(draft=draft):
                _, result = release(text, draft, 'What token is required?')
                self.assertTrue(result['debug']['claim_gate']['rejected'])

    def test_source_attribution_frame_does_not_create_false_limitation(self):
        answer, result = release('The coordinator authorizes schedule changes.',
            'According to the document excerpt, the coordinator authorizes schedule changes. [S1]',
            'Who authorizes schedule changes?')
        self.assertIn('coordinator authorizes schedule changes', answer)
        self.assertNotIn("couldn't verify", answer)
        self.assertEqual(result['debug']['claim_gate']['rejected'], [])

    def test_attribution_frame_cannot_hide_changed_identifier_or_condition(self):
        for text, draft in (
            ('Pump P-201 moves water.', 'According to the document excerpt, pump P-202 moves water.'),
            ('The pump moves water only after inspection.', 'According to the document excerpt, the pump moves water.')):
            with self.subTest(draft=draft):
                _, result = release(text, draft+' [S1]')
                self.assertTrue(result['debug']['claim_gate']['rejected'])

    def test_explicit_negative_with_source_scope_keeps_direct_answer(self):
        answer, result = release('No access credentials are listed.',
            'No access credentials are listed in the provided excerpt. [S1]',
            'What access credentials are listed?')
        self.assertIn('No access credentials are listed', answer)
        self.assertNotIn("couldn't verify", answer)
        self.assertEqual(result['debug']['claim_gate']['rejected'], [])

    def test_attribution_normalization_does_not_accept_arbitrary_suffix(self):
        _, result = release('No access credentials are listed.',
            'No access credentials are listed anywhere in the world. [S1]',
            'What access credentials are listed?')
        self.assertTrue(result['debug']['claim_gate']['rejected'])

    def test_refusal_does_not_turn_into_a_related_fact(self):
        answer, result = release(
            'The team crosses the ridge by cable car.',
            'The ridge elevation is not specified in the supplied text.',
            'What is the ridge elevation?')
        self.assertNotIn('cable car', answer)
        self.assertIn("couldn't find evidence", answer)
        self.assertTrue(result['debug']['claim_gate'].get('abstained'))
        self.assertEqual(result['debug']['claim_gate']['claims'], [])

    def test_false_refusal_can_recover_an_explicit_requested_relationship(self):
        answer, result = release('The budget is 42 dollars.',
                                 "I don't know the budget.", 'What is the budget?')
        self.assertIn('The budget is 42 dollars.', answer)
        self.assertFalse(result['debug']['claim_gate'].get('abstained'))

    def test_refusal_never_becomes_a_global_absence_claim(self):
        answer, _ = release('The archive is underground.',
                            'No replacement fee exists anywhere.',
                            'What is the archive replacement fee?')
        self.assertNotIn('No replacement fee exists', answer)
        self.assertNotIn('underground', answer)

    def test_requested_identifier_does_not_borrow_neighbor_assignments(self):
        answer, result = release(
            'Container X-401 is assigned to Alex. X-403 has no recorded assignee. X-402 is assigned to Sam.',
            'Container X-401 is assigned to Alex. X-403 has no recorded assignee. [S1]',
            'Who is assigned X-403?')
        self.assertIn('X-403 has no recorded assignee.', answer)
        self.assertNotIn('Alex', answer)
        self.assertNotIn('Sam', answer)
        self.assertTrue(any(r.get('reason') == 'Statement concerns a different requested identifier'
                            for r in result['debug']['claim_gate']['rejected']))

    def test_multiple_requested_identifiers_keep_both_supported_answers(self):
        answer, _ = release(
            'Container X-401 is assigned to Alex. X-402 is assigned to Sam.',
            'Container X-401 is assigned to Alex. X-402 is assigned to Sam. [S1]',
            'Who is assigned X-401 and X-402?')
        self.assertIn('Alex', answer)
        self.assertIn('Sam', answer)

    def test_supported_partial_answer_survives_missing_second_detail(self):
        answer, _ = release(
            'The budget is 42 dollars.',
            'The budget is 42 dollars. [S1] The launch date is not provided.',
            'What is the budget? What is the launch date?')
        self.assertIn('42 dollars', answer)
        self.assertIn('supplied passages', answer)

    def test_summary_keeps_related_equipment_conditions(self):
        answer, _ = release(
            'Valve V-202 must remain closed during shutdown.',
            'Valve V-202 must remain closed during shutdown. [S1]',
            'Summarize the P-101 shutdown procedure.')
        self.assertIn('Valve V-202 must remain closed', answer)


class RecoveryThroughChat(unittest.TestCase):
    setUp = fixtures.Checks.setUp
    tearDown = fixtures.Checks.tearDown
    upload = fixtures.Checks.upload
    send = fixtures.Checks.send
    rows = fixtures.Checks.rows

    def stream_text(self, text):
        original = fixtures.FakeModel.chat
        async def chat(client, **kwargs):
            if not kwargs.get('stream'):
                return await original(client, **kwargs)
            async def stream():
                yield {'message': {'content': text}}
            return stream()
        return patch.object(fixtures.FakeModel, 'chat', chat)

    def test_abstention_is_persisted_without_spurious_missing_citation_error(self):
        file = self.upload(data=b'The team crosses the ridge by cable car.')
        with self.stream_text('The ridge elevation is not specified in the supplied text.'):
            events = self.send('What is the ridge elevation?', use_files=True, file_ids=[file['id']])
        emitted = ''.join(e.get('content', '') for e in events if e['type'] == 'delta')
        self.assertNotIn('cable car', emitted)
        self.assertIn("couldn't find evidence", emitted)
        self.assertFalse([e for e in events if e['type'] == 'error'])
        self.assertEqual(events[-1]['status'], 'completed')
        self.assertEqual(emitted, self.rows()[-1]['content'])

    def test_bounded_complete_qa_recovers_weak_lexical_question(self):
        file = self.upload('procedure.md',
            b'# Scheduling\nThe coordinator authorizes schedule changes.\n# Feeding\nStaff feed the fish before dawn.',
            'text/markdown')
        unselected = self.upload('private.txt', b'Private schedule changes use CODE-999.')
        with patch.object(self.app.rag, 'retrieve', AsyncMock(return_value=([], 'fixture'))), \
             self.stream_text('The coordinator authorizes schedule changes. [S1]'):
            events = self.send('Who can approve changes to feeding time?', use_files=True, file_ids=[file['id']])
        self.assertEqual(events[-1]['status'], 'completed')
        row = self.rows()[-1]
        self.assertIn('coordinator authorizes', row['content'])
        self.assertNotIn('CODE-999', row['content'])
        self.assertTrue(row['sources'])
        self.assertTrue(all(s['file_id'] == file['id'] for s in row['sources']))
        with closing(self.app.get_connection()) as db:
            debug = json.loads(db.execute('SELECT details FROM rag_runs ORDER BY message_id DESC LIMIT 1').fetchone()[0])
        self.assertEqual(debug['acquisition'], 'bounded_complete_qa_recovery')
        self.assertEqual(debug['rounds'], 2)
        self.assertNotIn(unselected['id'], str(debug.get('evidence_bundle', {})))
        self.assertNotIn('Uncovered requests', row['content'])

    def test_complete_qa_recovery_does_not_choose_one_of_multiple_files(self):
        files = [self.upload(name, ('Feeding schedule changes require approval. '+label).encode())
                 for name, label in (('first.txt', 'First procedure.'), ('second.txt', 'Second procedure.'))]
        self.assertNotEqual(files[0]['id'], files[1]['id'])
        with patch.object(self.app.rag, 'retrieve', AsyncMock(return_value=([], 'fixture'))):
            self.send('Who approves feeding schedule changes?', use_files=True,
                      file_ids=[f['id'] for f in files])
        self.assertFalse([call for call in self.calls if call.get('stream')])
        self.assertIn("couldn't find relevant evidence", self.rows()[-1]['content'])

    def test_complete_qa_recovery_never_sends_a_truncated_large_document(self):
        file = self.upload('long.txt', b'Feeding schedule changes require coordinator approval. ' * 600)
        with patch.object(self.app.rag, 'retrieve', AsyncMock(return_value=([], 'fixture'))):
            self.send('Who approves feeding schedule changes?', use_files=True, file_ids=[file['id']])
        self.assertFalse([call for call in self.calls if call.get('stream')])
        self.assertIn("couldn't find relevant evidence", self.rows()[-1]['content'])

    def test_unrelated_question_still_avoids_generation(self):
        fixtures.Checks.test_no_evidence_does_not_hallucinate_a_model_answer(self)

    def test_complete_context_records_the_sources_actually_supplied(self):
        file = self.upload('manual.md', b'# Section 8\n\nThe team crosses the ridge by cable car.\n\n# Section 9\n\nWater is in the camp.', 'text/markdown')
        with self.stream_text('The team crosses the ridge by cable car. [S2]'):
            self.send('Summarize section 8.', use_files=True, file_ids=[file['id']])
        with closing(self.app.get_connection()) as db:
            debug = json.loads(db.execute('SELECT details FROM rag_runs ORDER BY message_id DESC LIMIT 1').fetchone()[0])
        self.assertEqual(debug['acquisition'], 'direct_complete')
        self.assertTrue(debug.get('sources'))
        self.assertEqual({s['id'] for s in debug['sources']},
                         {s['id'] for s in debug['evidence_bundle']['sources']})
        self.assertEqual({s['file_id'] for s in debug['sources']}, {file['id']})

    def test_ambiguous_assignment_does_not_choose_a_source_entity(self):
        file = self.upload(data=b'Container X-401 is assigned to Alex. X-402 is assigned to Sam.')
        with self.stream_text('Container X-401 is assigned to Alex. [S1]'):
            events = self.send('Who is assigned to it?', use_files=True, file_ids=[file['id']])
        answer = self.rows()[-1]['content']
        self.assertEqual(events[-1]['status'], 'completed')
        self.assertIn('specify', answer.lower())
        self.assertNotIn('Alex', answer)
        self.assertNotIn('Sam', answer)
        self.assertFalse([c for c in self.calls if c.get('stream')])

    def test_assignment_reference_reuses_only_unique_immediate_user_entity(self):
        file = self.upload(data=b'Container X-401 is assigned to Alex. X-402 is assigned to Sam.')
        with self.stream_text('Container X-401 is assigned to Alex. [S1]'):
            self.send('Who is assigned X-401?', use_files=True, file_ids=[file['id']])
            parent = self.rows()[-1]['id']
            self.calls.clear()
            events = self.send('Who is assigned to it?', parent_id=parent,
                               use_files=True, file_ids=[file['id']])
        answer = self.rows()[-1]['content']
        self.assertEqual(events[-1]['status'], 'completed')
        self.assertIn('Alex', answer)
        self.assertNotIn('Sam', answer)

    def test_unrelated_immediate_question_cannot_reuse_an_older_entity(self):
        file = self.upload(data=b'Container X-401 is assigned to Alex. X-402 is assigned to Sam. Arrival time is unknown.')
        with self.stream_text('Container X-401 is assigned to Alex. [S1]'):
            self.send('Who is assigned X-401?', use_files=True, file_ids=[file['id']])
            self.send('What is the arrival time?', parent_id=self.rows()[-1]['id'],
                      use_files=True, file_ids=[file['id']])
            self.calls.clear()
            events = self.send('Who is assigned to it?', parent_id=self.rows()[-1]['id'],
                               use_files=True, file_ids=[file['id']])
        answer = self.rows()[-1]['content']
        self.assertEqual(events[-1]['status'], 'completed')
        self.assertIn('specify', answer.lower())
        self.assertNotIn('Alex', answer)
        self.assertFalse([c for c in self.calls if c.get('stream')])


if __name__ == '__main__':
    unittest.main()
