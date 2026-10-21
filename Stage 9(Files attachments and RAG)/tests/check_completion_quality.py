"""Development regressions for support preservation and semantic tool intent."""
import asyncio
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from RAG.claim_gate import release_answer,review_draft
from RAG.evidence_contract import direct_fact,supported_by
from RAG.table_intent import deterministic,validate,catalog
from RAG.table_tools import analyze,tables_from_blocks

SID='SOURCE_'+'a'*24
def source(text):return {'id':SID,'file_id':'f','text':text,'metadata':{},'fingerprint':'a'*64}
def release(text,draft,question='What does the pump do?'):
    s=source(text);result={'sources':[s],'debug':{}}
    with patch('RAG.claim_gate.authoritative',return_value={SID:s}):
        answer=release_answer(None,1,draft.replace('[S1]','['+SID+']'),result,question)
    return answer,result
def rows(headers,values):
    return [{'id':str(i),'type':'row','table':'CSV','headers':headers,'row':i+2,'cells':dict(zip(headers,v))} for i,v in enumerate(values)]

class ClaimQuality(unittest.TestCase):
    def test_explicit_author_relationship_is_a_direct_answer(self):
        text='Authors: Michael Munn and David Pitman'
        answer,result=release(text,'Michael Munn and David Pitman wrote the book. [S1]','Who wrote the book?')
        self.assertNotIn("couldn't verify",answer);self.assertNotIn('>',answer)
        self.assertEqual(len(result['debug']['claim_gate']['claims']),1)
    def test_explicit_byline_can_skip_generation(self):
        fact=direct_fact('Who wrote Explainable AI for Practitioners?',{SID:source('Explainable AI for Practitioners\nby Michael Munn and David Pitman\nCopyright 2022')})
        self.assertEqual(fact['text'],'The authors are Michael Munn and David Pitman.')
    def test_names_are_not_authorship_without_relationship(self):
        self.assertIsNone(direct_fact('Who wrote the book?',{SID:source('A book review mentions Michael Munn and David Pitman.')}))
    def test_partial_answer_keeps_supported_claim_not_failed_neighbor(self):
        answer,result=release('The pump moves water.','The pump moves water. It cures cancer. [S1]')
        self.assertTrue(answer.startswith('The pump moves water. ['));self.assertNotIn('cures cancer',answer)
        self.assertFalse(result['debug']['claim_gate']['fallback'])
    def test_lexical_overlap_does_not_verify_causality(self):
        answer,result=release('The pump moves water. Water is used during maintenance.','The pump moves water because water prevents maintenance. [S1]')
        self.assertTrue(result['debug']['claim_gate']['rejected']);self.assertNotIn('because',answer)
    def test_pdf_line_wrap_cannot_drop_condition(self):
        self.assertIsNone(supported_by('the pump moves water.',{SID:source('Only after safety approval,\nthe pump moves water.')},'What does the pump do?'))
    def test_factual_heading_is_not_exempt(self):
        _,result=release('The pump moves water.','# The pump cures cancer [S1]\n\nThe pump moves water. [S1]')
        self.assertTrue(result['debug']['claim_gate']['rejected'])
    def test_wrong_citation_cannot_be_silently_redirected(self):
        _,result=release('The pump moves water.','The pump moves water. [SOURCE_'+('b'*24)+']')
        self.assertTrue(result['debug']['claim_gate']['rejected'])
    def test_source_exact_uncited_statement_gets_evidenced_citation(self):
        answer,result=release('The pump moves water.','The pump moves water.')
        self.assertEqual(answer,'The pump moves water. ['+SID+']')
    def test_negated_name_is_not_short_answer_support(self):
        _,result=release('The project codename is not Blue Falcon.','Blue Falcon [S1]','What is the project codename?')
        self.assertTrue(result['debug']['claim_gate']['rejected'])
    def test_review_off_does_not_call_model(self):
        provider=type('Provider',(),{'structured':AsyncMock(side_effect=AssertionError('disabled'))})()
        result={'sources':[source('The pump moves water.')],'debug':{}}
        with patch.dict(os.environ,{'RAG_CLAIM_REVIEW':'off'}):
            asyncio.run(review_draft(provider,None,{'conversation_id':1},'A draft.',result,'Explain.'))
        provider.structured.assert_not_called();self.assertEqual(result['debug']['claim_review']['status'],'semantic_review_disabled')

class TableIntentQuality(unittest.TestCase):
    def test_exact_change_preserves_all_rows_without_model(self):
        blocks=rows(['Month','Sales'],[('March','80'),('April','60')])
        spec=deterministic('How did Sales change from March to April as a percentage?',tables_from_blocks(blocks))
        self.assertEqual(spec['filters'],[])
        self.assertEqual(analyze(blocks,spec)['comparisons'][0]['metrics']['percent_change']['value'],'-25.000000')
    def test_total_spending_ranks_sum_not_max(self):
        blocks=rows(['Department','Spend'],[('Engineering','80'),('Support','50'),('Engineering','20')])
        spec=deterministic('Which department spent more money, and why?',tables_from_blocks(blocks))
        self.assertEqual(spec['aggregates'][0]['op'],'sum');self.assertEqual(spec['comparisons'],[])
        self.assertEqual(analyze(blocks,spec)['ranking']['entries'][0]['value'],'100')
    def test_invented_missing_value_filter_rejected(self):
        blocks=rows(['Period','Amount'],[('Q1','10'),('Q2','20')]);table=tables_from_blocks(blocks)['CSV']
        spec={'group_by':[],'aggregates':[{'op':'sum','column':'Amount'}],'filters':[{'column':'Amount','op':'ne','value':'unknown'}]}
        with self.assertRaisesRegex(ValueError,'requested condition'):validate('Total Amount',table,spec)
    def test_wrong_aggregate_rejected(self):
        table=tables_from_blocks(rows(['Department','Spend'],[('A','80')]))['CSV']
        with self.assertRaisesRegex(ValueError,'aggregation'):validate('total Spend',table,{'aggregates':[{'op':'max','column':'Spend'}]})
    def test_full_catalog_reaches_values_after_first_three_rows(self):
        table=tables_from_blocks(rows(['Period','Amount'],[(str(i),str(i*10)) for i in range(40)]))
        info=catalog(table,'compare 17 and 21')[0]['columns'][0]
        self.assertIn('17',info['values']);self.assertIn('21',info['values']);self.assertFalse(info['complete'])
    def test_percentage_points_use_explicit_units(self):
        blocks=rows(['Period','Rate (%)'],[('Q1','12'),('Q2','15')])
        spec={'table':'CSV','group_by':['Period'],'aggregates':[{'op':'average','column':'Rate (%)'}],
            'comparisons':[{'aggregate':0,'baseline':{'Period':'Q1'},'current':{'Period':'Q2'},'metrics':['percentage_point_change']}]}
        self.assertEqual(analyze(blocks,spec)['comparisons'][0]['metrics']['percentage_point_change']['value'],'3.000000')
        for b in blocks:b['headers']=['Period','Rate'];b['cells']['Rate']=b['cells'].pop('Rate (%)')
        spec['aggregates'][0]['column']='Rate'
        with self.assertRaisesRegex(ValueError,'explicitly percentage'):analyze(blocks,spec)
    def test_fraction_percentage_representation_is_explicit(self):
        column='Conversion percentage (fraction)';blocks=rows(['Period',column],[('Q1','.12'),('Q2','.15')])
        spec={'table':'CSV','group_by':['Period'],'aggregates':[{'op':'average','column':column}],
            'comparisons':[{'aggregate':0,'baseline':{'Period':'Q1'},'current':{'Period':'Q2'},'metrics':['percentage_point_change']}]}
        self.assertEqual(analyze(blocks,spec)['comparisons'][0]['metrics']['percentage_point_change']['value'],'3.000000')
    def test_unknown_subset_never_dropped(self):
        table=tables_from_blocks(rows(['Period','Amount'],[('Q1','10'),('Q2','20')]))
        self.assertIsNone(deterministic('For West only, what is the percentage change in Amount from Q1 to Q2?',table))

if __name__=='__main__':unittest.main()
