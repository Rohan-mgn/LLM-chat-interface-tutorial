"""Compact labels, shared title cells, reference tables and supplied CAD layouts."""
import os
from pathlib import Path
import sys
import unittest

STAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(STAGE))
import check_rag as fixtures
from RAG.drawing_extract import title_fields
from RAG.drawing_chat import metadata_answer

FIXTURES=Path(os.environ.get('DRAWING_LAYOUT_FIXTURE_DIR',STAGE.parent/'Docs'))
QUESTION='What are the DRAWING NO, PROJECT, DRAWING TITLE, PROJECT NO. and REV. of all these PDFs?'
EXPECTED={
    '5. 1134-C 1.pdf':{
        'project_title':'MNW PROCESS PLATFORM BOMBAY HIGH FIELD',
        'drawing_title':'PIPING AND INSTRUMENTATION DIAGRAM FUEL GAS CONDITIONING SKID',
        'project_number':'4937','drawing_number':'1134-C','revision':'6'},
    'page_12.pdf':{
        'project_title':'SAKURA PROJECT',
        'drawing_title':'PIPING & INSTRUMENTATION DIAGRAM BATTERY LIMIT DIAGRAM PART 1',
        'project_number':'0-8988-20-0000','drawing_number':'D-A000-1225-0101 (A000)','revision':'1A'},
    '6214-B-13241-001-VER-C0300.pdf':{
        'project_title':'LIFE EXTENSION OF WELL PLATFORM-03',
        'drawing_title':'PIPING & INSTRUMENTATION DIAGRAM FIRE FIGHTING SYSTEM WI-2 WELL PLATFORM',
        'project_number':'6214','drawing_number':'LEWP-B-170-1141 SHT001','revision':'3'}}


def page_fixture():
    page={'words':[],'paths':[]}
    def word(text,x,y,width=None):
        bounds=[x,y,x+(width or len(text)*5),y+10]
        page['words'].append({'id':str(len(page['words'])),'text':text,'bbox':bounds,'pdf_bbox':bounds})
    def line(x,y,r,b):page['paths'].append({'kind':'line','bbox':[x,y,r,b]})
    return page,word,line


class LayoutTests(unittest.TestCase):
    def test_two_titles_share_cell_without_copying_each_others_labels_or_values(self):
        page,word,line=page_fixture()
        page['paths'].append({'kind':'rectangle','bbox':[20,300,780,430]})
        for text,x,y in [('PROJECT',30,310),('TITLE:',70,310),('EXAMPLE PROJECT',230,310),
                         ('DRAWING',30,350),('TITLE:',75,350),('PROCESS DIAGRAM',230,350),('UNIT 2',230,380)]:word(text,x,y)
        fields=title_fields(page)
        self.assertEqual({f['key']:f['value'] for f in fields},{'project_title':'EXAMPLE PROJECT','drawing_title':'PROCESS DIAGRAM UNIT 2'})
        project=next(f for f in fields if f['key']=='project_title')
        self.assertLessEqual(project['bbox'][3],350)

    def test_polyline_borders_and_compact_number_labels(self):
        page,word,line=page_fixture()
        page['paths'].append({'kind':'curve','bbox':[20,350,780,430],
            'points':[[780,430],[20,430],[20,350],[780,350],[780,430]],'path':None})
        line(20,380,780,380);line(200,350,200,430);line(700,350,700,430)
        for text,x,y in [('JOB',30,360),('No.',50,360),('P-53',30,400),('DWG.No.',220,360),('TEST-1234',220,400),('REV.',710,360),('6',710,400)]:word(text,x,y)
        self.assertEqual({f['key']:f['value'] for f in title_fields(page)},
                         {'project_number':'P-53','drawing_number':'TEST-1234','revision':'6'})

    def test_reference_drawing_table_is_not_current_drawing_identity(self):
        page,word,line=page_fixture()
        for bounds in ([20,20,780,50],[20,50,200,80],[200,50,780,80],[20,80,200,110]):
            page['paths'].append({'kind':'rectangle','bbox':bounds})
        for text,x,y in [('REFERENCE',220,30),('DRAWINGS',275,30),('DRAWING',30,60),('NO.',75,60),('TITLE',230,60),('WRONG-9999',30,90)]:word(text,x,y)
        self.assertFalse([f for f in title_fields(page) if f['key']=='drawing_number'])


class SuppliedLayoutTests(unittest.TestCase):
    setUp=fixtures.Checks.setUp
    tearDown=fixtures.Checks.tearDown
    upload=fixtures.Checks.upload
    send=fixtures.Checks.send
    rows=fixtures.Checks.rows

    @unittest.skipUnless(sys.platform=='win32' and all((FIXTURES/name).is_file() for name in EXPECTED),
                         'Set DRAWING_LAYOUT_FIXTURE_DIR to the three supplied PDFs on Windows')
    def test_all_three_supplied_pdfs_have_independent_saved_evidence(self):
        files=[self.upload(name,(FIXTURES/name).read_bytes(),'application/pdf') for name in EXPECTED]
        events=self.send(QUESTION,use_files=True,file_ids=[f['id'] for f in files])
        self.assertEqual(events[-1]['status'],'completed',events)
        answer=self.rows()[-1]
        self.assertEqual(len(answer['tool_evidence']),3)
        self.assertEqual(''.join(e.get('content','') for e in events if e['type']=='delta'),answer['content'])
        for tool,file in zip(answer['tool_evidence'],files):
            with self.subTest(file=file['original_filename']):
                evidence=self.client.get(f'/conversations/{self.cid}/tool-evidence/{tool["id"]}').json()
                self.assertEqual(evidence['file_id'],file['id'])
                self.assertEqual({k:v['value'] for k,v in evidence['result']['field_results'].items()},EXPECTED[file['original_filename']])
                self.assertTrue(evidence['source_regions'])
                if file['original_filename'].startswith('6214'):
                    self.assertEqual(evidence['result']['alternate_drawing_numbers'],[{'label':'NPCC DRG. NO.','value':'6214-B-13241 SHT001'}])
                    primary=evidence['result']['field_results']['drawing_number']['fields'][0]
                    self.assertEqual(primary['components'],['LEWP','B','170','1141'])
        self.assertNotIn('A792-170-16-47-1002',answer['content'])
        self.assertNotIn('unresolved',answer['content'])
        self.assertFalse(self.calls,'Metadata must be extracted from each PDF, not guessed by a model')


if __name__=='__main__':unittest.main()
