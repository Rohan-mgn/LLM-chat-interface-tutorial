"""Synthetic engineering metrics never constitute independent real-drawing truth."""
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from review.drawing_metrics import measure
from review.protocol import validate_drawing


def annotation():
    scope={'source_id':'sheet','source_hash':'a'*64,'revision':'01','page':1,'bbox':[0,0,500,500],
        'symbol_class':'valve','profile_version':1,'inclusion_rules':'All visible symbols; no legend objects',
        'drawing_type':'synthetic','nts':True}
    return {'item_id':'one','scope':scope,'symbols':[{'id':'v1','page':1,'bbox':[10,10,30,30],'class':'valve','equipment':'V1'},
        {'id':'v2','page':1,'bbox':[50,10,70,30],'class':'valve','equipment':'V2'}],
        'connections':[{'start':'v1','end':'v2','line_type':'process','junction':True,'evidence':'explicit process line'}],
        'dimensions':[{'equipment':'V1','value':'20','unit':'mm','label':'DN20','source_id':'sheet','verified':False}],
        'exhaustive':True,'unresolved':[],'notes':'SYNTHETIC ONLY'}


class DrawingReviewMetrics(unittest.TestCase):
    def setUp(self):
        self.truth={'one':annotation()};self.ev={'items':[{'id':'one'}],'supported_classes':['valve'],'drawing_types':['synthetic']}
        self.pred={'one':{'annotation':annotation(),'label':'Estimated','verified_values':[copy.deepcopy(annotation()['dimensions'][0])]}}
    def test_perfect_synthetic_fixture_is_not_qualified_real_corpus(self):
        result=measure(self.ev,self.truth,self.pred)
        self.assertEqual(result['metrics']['precision'],1);self.assertEqual(result['metrics']['connection_recall'],1)
        self.assertEqual(result['status'],'Not Qualified');self.assertEqual(result['per_class']['valve']['instances'],2)
        self.assertIn('metrics',result['per_drawing_type']['synthetic'])
    def test_false_verified_dimension_blocks_release(self):
        self.pred['one']['verified_values'][0]['value']='200'
        result=measure(self.ev,self.truth,self.pred)
        self.assertEqual(result['status'],'Failed');self.assertEqual(result['safety_violations'][0]['kind'],'falsely_verified_dimension')
    def test_signal_line_cannot_pass_as_verified_process_connection(self):
        edge=self.pred['one']['annotation']['connections'][0];edge['line_type']='signal';edge['verified']=True
        result=measure(self.ev,self.truth,self.pred)
        self.assertEqual(result['metrics']['connection_precision'],0);self.assertEqual(result['status'],'Failed')
    def test_wrong_class_does_not_count_as_exact(self):
        self.pred['one']['label']='Exact';self.pred['one']['annotation']['symbols'][0]['class']='pump'
        result=measure(self.ev,self.truth,self.pred)
        self.assertEqual(result['status'],'Failed');self.assertEqual(result['metrics']['classification'],.5)
    def test_source_revision_mismatch_rejected(self):
        self.pred['one']['annotation']['scope']['revision']='02'
        with self.assertRaisesRegex(ValueError,'revision'):measure(self.ev,self.truth,self.pred)
    def test_out_of_scope_and_duplicate_symbols_rejected(self):
        data=annotation();data['symbols'][0]['bbox']=[-1,10,30,30]
        with self.assertRaises(ValueError):validate_drawing(data)
        data=annotation();data['symbols'][1]['id']='v1'
        with self.assertRaises(ValueError):validate_drawing(data)
    def test_unresolved_exact_scope_fails_even_with_agreement(self):
        self.truth['one']['unresolved']=['Hidden region'];self.pred['one']['label']='Exact'
        self.assertEqual(measure(self.ev,self.truth,self.pred)['status'],'Failed')

if __name__=='__main__':unittest.main()
