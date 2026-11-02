"""Drawing attachment scope and mixed native/outlined title blocks."""
import os
from pathlib import Path
import sys
import unittest

STAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(STAGE))
import check_rag as fixtures
from check_drawing_metadata import metadata_pdf
from RAG.drawing_ocr import merge_words

QUESTION='What are the PROJECT, DRAWING TITLE, PROJECT NO, DRAWING NO and REV of this PDF?'
REAL_PDF=Path(os.environ.get('DRAWING_MIXED_FIXTURE',STAGE.parent/'Docs/page_12.pdf'))


class MixedTextTests(unittest.TestCase):
    def test_native_digit_is_not_replaced_by_ocr_letter(self):
        native=[{'text':'1','id':'native','bbox':[10,10,20,30]}]
        ocr=[{'text':'I','id':'ocr-value','bbox':[12,12,18,29]},
             {'text':'TITLE','id':'ocr-label','bbox':[0,0,30,8]}]
        self.assertEqual(merge_words(native,ocr),[native[0],ocr[1]])


class DrawingSelectionTests(unittest.TestCase):
    setUp=fixtures.Checks.setUp
    tearDown=fixtures.Checks.tearDown
    upload=fixtures.Checks.upload
    send=fixtures.Checks.send
    rows=fixtures.Checks.rows

    def evidence(self):
        answer=self.rows()[-1]
        self.assertEqual(len(answer['tool_evidence']),1,answer)
        tool=answer['tool_evidence'][0]
        return self.client.get(f'/conversations/{self.cid}/tool-evidence/{tool["id"]}').json()

    def test_new_attachment_overrides_old_drawing_and_explicit_name_overrides_attachment(self):
        first=self.upload('first.pdf',metadata_pdf('FIRST-0001'),'application/pdf')
        self.send(QUESTION,use_files=True,file_ids=[first['id']])
        second=self.upload('second.pdf',metadata_pdf('SECOND-0002'),'application/pdf')
        ids=[first['id'],second['id']]
        events=self.send(QUESTION,use_files=True,file_ids=ids,attachment_ids=[second['id']])
        self.assertEqual(events[-1]['status'],'completed',events)
        self.assertEqual(self.evidence()['file_id'],second['id'])
        self.assertIn('SECOND-0002',self.rows()[-1]['content'])
        self.assertNotIn('FIRST-0001',self.rows()[-1]['content'])
        self.send(QUESTION+' Use first.pdf.',use_files=True,file_ids=ids,attachment_ids=[second['id']])
        self.assertEqual(self.evidence()['file_id'],first['id'])

    def test_generic_question_does_not_silently_reuse_prior_scope(self):
        first=self.upload('first.pdf',metadata_pdf('FIRST-0001'),'application/pdf')
        second=self.upload('second.pdf',metadata_pdf('SECOND-0002'),'application/pdf')
        ids=[first['id'],second['id']]
        self.send(QUESTION+' Use first.pdf.',use_files=True,file_ids=ids)
        self.send(QUESTION,use_files=True,file_ids=ids)
        self.assertIn('Which selected drawing',self.rows()[-1]['content'])
        self.assertFalse(self.rows()[-1]['tool_evidence'])

    def test_unselected_named_pdf_never_falls_back_to_previous_drawing(self):
        first=self.upload('first.pdf',metadata_pdf('FIRST-0001'),'application/pdf')
        self.send(QUESTION,use_files=True,file_ids=[first['id']])
        self.send(QUESTION+' Use page_12.pdf.',use_files=True,file_ids=[first['id']])
        self.assertIn('Select or attach',self.rows()[-1]['content'])
        self.assertNotIn('FIRST-0001',self.rows()[-1]['content'])
        self.assertFalse(self.rows()[-1]['tool_evidence'])

    def test_named_followup_preserves_requested_fields_but_changes_file(self):
        first=self.upload('first.pdf',metadata_pdf('FIRST-0001'),'application/pdf')
        second=self.upload('second.pdf',metadata_pdf('SECOND-0002'),'application/pdf')
        ids=[first['id'],second['id']]
        self.send(QUESTION+' Use first.pdf.',use_files=True,file_ids=ids)
        self.send('What about second.pdf?',use_files=True,file_ids=ids)
        evidence=self.evidence()
        self.assertEqual(evidence['file_id'],second['id'])
        self.assertEqual(len(evidence['result']['field_results']),5)
        self.assertEqual(evidence['result']['field_results']['drawing_number']['value'],'SECOND-0002')

    @unittest.skipUnless(sys.platform=='win32' and REAL_PDF.is_file(),'Set DRAWING_MIXED_FIXTURE to page_12.pdf on Windows')
    def test_supplied_mixed_title_block_after_previous_drawing(self):
        first=self.upload('previous.pdf',metadata_pdf('PREVIOUS-0001'),'application/pdf')
        self.send(QUESTION,use_files=True,file_ids=[first['id']])
        file=self.upload(REAL_PDF.name,REAL_PDF.read_bytes(),'application/pdf')
        events=self.send(QUESTION,use_files=True,file_ids=[first['id'],file['id']],attachment_ids=[file['id']])
        self.assertEqual(events[-1]['status'],'completed',events)
        evidence=self.evidence()
        self.assertEqual(evidence['file_id'],file['id'])
        fields=evidence['result']['field_results']
        self.assertEqual({k:v['value'] for k,v in fields.items()},{
            'project_title':'SAKURA PROJECT',
            'drawing_title':'PIPING & INSTRUMENTATION DIAGRAM BATTERY LIMIT DIAGRAM PART 1',
            'project_number':'0-8988-20-0000','drawing_number':'D-A000-1225-0101 (A000)','revision':'1A'})
        self.assertEqual(fields['project_number']['fields'][0]['source_label'],'JOB CODE')
        self.assertTrue(evidence['source_regions'])
        answer=self.rows()[-1]['content']
        self.assertEqual(''.join(e.get('content','') for e in events if e['type']=='delta'),answer)
        self.assertIn(r'Source: page\_12.pdf',answer)
        self.assertNotIn('PREVIOUS-0001',answer)
        self.assertNotIn('MTP/CAV/P902/70000/009',answer)
        self.assertFalse(self.calls,'Drawing fields must come from source evidence')


if __name__=='__main__':unittest.main()
