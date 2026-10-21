"""Adversarial development cases frozen before the boundary fixes."""
import asyncio
import copy
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from RAG.claim_gate import release_answer, review_draft
from RAG.evidence_contract import supported_by, source_synthesis, named_answer_supported
from RAG.table_intent import validate, deterministic
from RAG.table_tools import tables_from_blocks

A = 'SOURCE_' + 'a' * 24
B = 'SOURCE_' + 'b' * 24


def source(sid, text):
    return {'id': sid, 'file_id': sid, 'text': text, 'metadata': {}, 'fingerprint': 'f' * 64}


class ClaimBoundaries(unittest.TestCase):
    def test_inline_citation_cannot_borrow_later_sentence_source(self):
        sources = {A: source(A, 'The valve closes.'), B: source(B, 'The pump moves water.')}
        result = {'sources': list(sources.values()), 'debug': {}}
        with patch('RAG.claim_gate.authoritative', return_value=sources):
            release_answer(None, 1, f'The pump moves water. [{A}] The valve closes. [{B}]', result, 'Explain.')
        self.assertEqual(len(result['debug']['claim_gate']['rejected']), 2)

    def test_draft_line_wrap_cannot_remove_condition(self):
        sources = {A: source(A, 'The pump moves water.')}
        result = {'sources': list(sources.values()), 'debug': {}}
        with patch('RAG.claim_gate.authoritative', return_value=sources):
            release_answer(None, 1, f'Only after approval,\nThe pump moves water. [{A}]', result, 'Explain.')
        self.assertFalse(any(c.get('method') == 'source_exact' for c in result['debug']['claim_gate']['claims']))

    def test_safe_active_passive_equivalence(self):
        self.assertIsNotNone(supported_by('Water is moved by the pump.', {A: source(A, 'The pump moves water.')}, 'Explain.'))
        self.assertIsNone(supported_by('The pump is moved by water.', {A: source(A, 'The pump moves water.')}, 'Explain.'))

    def test_summary_recovery_keeps_process_verbs_and_imperatives(self):
        sources={A:source(A,'The sun warms water. Water vapor becomes tiny drops.'),
                 B:source(B,'Turn the motor off. Do not open the casing while the pump is pressurized.')}
        manifest={'required_sections':[{'source_ids':[A]},{'source_ids':[B]}]}
        recovered=source_synthesis('Summarize each section.',sources,manifest)
        self.assertEqual({r['text'] for r in recovered},{'The sun warms water.','Water vapor becomes tiny drops.',
            'Turn the motor off.','Do not open the casing while the pump is pressurized.'})

    def test_topic_fragment_cannot_satisfy_conceptual_request(self):
        self.assertFalse(named_answer_supported('global explanations',source(A,'The topic is global explanations.'),
            'Contrast local and global explanations.'))

    def test_partial_qa_recovers_other_complete_supported_sentences(self):
        sources={A:source(A,'The pump moves water. The valve controls flow.')}
        result={'sources':list(sources.values()),'debug':{}}
        with patch('RAG.claim_gate.authoritative',return_value=sources):
            answer=release_answer(None,1,f'The pump moves water. The valve cures cancer. [{A}]',result,'What do the pump and valve do?')
        self.assertIn('The valve controls flow.',answer)
        self.assertNotIn('cures cancer',answer)

    def test_semantic_quote_cannot_drop_source_condition(self):
        sources = {A: source(A, 'Only after approval, the pump transfers water.')}
        body = 'The pump moves water.'
        provider = type('Provider', (), {'structured': AsyncMock(return_value={'unsupported': False, 'findings': [],
            'claims': [{'claim': body, 'source_id': A, 'quote': 'the pump transfers water.', 'status': 'supported', 'replacement': ''}]})})()
        result = {'sources': list(sources.values()), 'debug': {}}
        job = {'conversation_id': 1, 'queue': asyncio.Queue()}
        with patch.dict(os.environ, {'RAG_CLAIM_REVIEW': 'always'}), patch('RAG.claim_gate.authoritative', return_value=sources), patch('RAG.evidence_release.validate_job'):
            asyncio.run(review_draft(provider, None, job, f'{body} [{A}]', result, 'Explain.'))
        self.assertFalse(result['debug'].get('semantic_claims'))


class TableBoundaries(unittest.TestCase):
    def setUp(self):
        rows = [{'id': str(i), 'type': 'row', 'table': 'CSV', 'headers': ['Period', 'Sales', 'Cost'],
                 'row': i + 2, 'cells': {'Period': period, 'Sales': sales, 'Cost': cost}}
                for i, (period, sales, cost) in enumerate([('Q1', '100', '50'), ('Q2', '125', '60')])]
        self.table = tables_from_blocks(rows)['CSV']
        self.spec = {'group_by': ['Period'], 'filters': [], 'aggregates': [{'column': 'Sales', 'op': 'sum'}],
                     'comparisons': [{'aggregate': 0, 'baseline': {'Period': 'Q1'}, 'current': {'Period': 'Q2'}, 'metrics': ['percent_change']}]}

    def test_wrong_measure_rejected(self):
        self.spec['aggregates'][0]['column'] = 'Cost'
        with self.assertRaises(ValueError): validate('Percentage change in total Sales from Q1 to Q2?', self.table, self.spec)

    def test_wrong_comparison_metric_rejected(self):
        self.spec['comparisons'][0]['metrics'] = ['ratio']
        with self.assertRaises(ValueError): validate('Percentage change in Sales from Q1 to Q2?', self.table, self.spec)

    def test_reversed_filter_direction_rejected(self):
        self.spec.update(group_by=[], comparisons=[], filters=[{'column': 'Sales', 'op': 'lt', 'value': '100'}])
        with self.assertRaises(ValueError): validate('Total Sales where Sales is above 100', self.table, self.spec)

    def test_requested_population_cannot_be_omitted(self):
        self.spec.update(group_by=[], comparisons=[])
        with self.assertRaises(ValueError): validate('Total Sales where Sales is above 100', self.table, self.spec)

    def test_mixed_explicit_aggregates_remain_valid(self):
        self.spec.update(group_by=[], comparisons=[], aggregates=[{'column': 'Sales', 'op': 'sum'}, {'column': 'Cost', 'op': 'average'}])
        validate('Total Sales and average Cost', self.table, self.spec)

    def test_selector_does_not_swallow_trailing_population(self):
        spec=deterministic('Percentage change in Sales from Q1 to Q2 for West only?',
            tables_from_blocks([{'id':str(i),'type':'row','table':'CSV','row':i+2,
                'headers':['Period','Zone','Sales'],'cells':dict(zip(['Period','Zone','Sales'],r))}
                for i,r in enumerate([('Q1','West','12'),('Q2','West','18'),('Q1','East','90')])]))
        self.assertEqual(spec['comparisons'][0]['current'],{'Period':'Q2'})
        self.assertEqual(spec['filters'],[{'column':'Zone','op':'eq','value':'West'}])

    def test_selector_does_not_swallow_denominator_instruction(self):
        spec=deterministic('Percentage change in Sales from Q1 to Q2 using the signed starting balance as the denominator?',{'CSV':self.table})
        self.assertEqual(spec['comparisons'][0]['current'],{'Period':'Q2'})

    def test_unknown_selector_suffix_cannot_be_invented_group(self):
        self.assertIsNone(deterministic('Percentage change in Sales from Q1 to Q2 excluding damaged orders?',{'CSV':self.table}))

    def test_before_and_after_are_legitimate_period_labels(self):
        import copy
        table=copy.deepcopy(self.table)
        table['rows'][0]['cells']['Period']='Before';table['rows'][1]['cells']['Period']='After'
        spec=deterministic('Percentage change in average Sales from Before to After?',{'CSV':table})
        self.assertIsNotNone(spec)
        self.assertEqual(spec['aggregates'][0]['op'],'average')

    def test_explicit_rank_grammar_preserves_sum_and_ties(self):
        spec=deterministic('Rank the periods by total Sales, highest first. Show the highest rank including ties.',{'CSV':self.table})
        self.assertIsNotNone(spec)
        self.assertEqual(spec['aggregates'][0]['op'],'sum')
        self.assertEqual(spec['ranking'],{'aggregate':0,'direction':'descending','limit':1})


if __name__ == '__main__': unittest.main()
