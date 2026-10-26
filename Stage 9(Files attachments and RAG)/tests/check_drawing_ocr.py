"""Outlined title-block OCR, provenance, missing identifiers and cache recovery."""
import copy
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

STAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STAGE))
import check_rag as fixtures
from check_drawing_metadata import metadata_pdf, QUESTION
from RAG import drawings
from RAG.drawing_extract import extract_page, ruled_cell
from RAG.drawing_chat import metadata_answer
from RAG.drawing_ocr import supplement_title_block

REAL_PDF = Path(os.environ.get('DRAWING_OUTLINE_FIXTURE', STAGE.parent / 'Docs/C20001-HS-NQL-PID-2077.pdf'))


def alias_pdf():
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject
    reader = PdfReader(io.BytesIO(metadata_pdf()))
    writer = PdfWriter()
    page = writer.add_page(reader.pages[0])
    stream = DecodedStreamObject()
    stream.set_data(page.get_contents().get_data().replace(b'(DRAWING TITLE:)', b'(TITLE:)')
                    .replace(b'(EXAMPLE PROGRAM)', b'(EXAMPLE PROGRAM PROJECT)'))
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


class OCRTests(unittest.TestCase):
    def fixture(self):
        with tempfile.TemporaryDirectory(dir=STAGE / 'tests/.artifacts') as directory:
            path = Path(directory) / 'fixture.pdf'
            path.write_bytes(alias_pdf())
            return extract_page(path, 1)

    def test_letter_strokes_are_not_cell_borders(self):
        paths = [{'kind': 'line', 'bbox': bounds} for bounds in
                 ([0, 0, 200, 0], [0, 50, 200, 50], [0, 0, 0, 50], [200, 0, 200, 50],
                  [45, 10, 45, 25], [20, 8, 25, 8], [20, 22, 25, 22])]
        self.assertEqual(ruled_cell({'paths': paths}, [10, 10, 35, 20]), [0, 0, 200, 50])
        paths[2]['bbox'] = [0, 0, 0, 10]
        self.assertIsNone(ruled_cell({'paths': paths}, [10, 10, 35, 20]))

    def test_title_alias_and_project_word_in_value(self):
        data = self.fixture()
        _, _, result = metadata_answer(data, QUESTION)
        self.assertEqual(result['field_results']['project_title']['value'], 'EXAMPLE PROGRAM PROJECT')
        self.assertEqual(result['field_results']['drawing_title']['value'], 'PRIMARY PRIMARY PROCESS')

    def test_ocr_fields_preserve_source_regions_and_do_not_infer_project_number(self):
        data = self.fixture()
        # Remove the actual project-number column, not just its cached answer.
        words = [{**w, 'origin': 'windows_ocr'} for w in data['words']
                 if not (w['bbox'][0] < 240 and w['bbox'][1] > 350)]
        data['words'] = []
        data['fields'] = []
        with patch('RAG.drawing_ocr.title_block_words', return_value=(words, [[0, 250, 800, 450]])):
            supplement_title_block('fixture.pdf', data)
        answer, regions, result = metadata_answer(data, QUESTION)
        self.assertIsNone(result['field_results']['project_number']['value'])
        self.assertEqual(result['field_results']['drawing_number']['value'], 'TEST-ENG-0001 SHT1')
        self.assertIn('using OCR', answer)
        self.assertTrue(regions)
        self.assertTrue(all(f['origin'] == 'windows_ocr' for f in regions))
        self.assertTrue(all(not f['independently_verified'] for f in regions))
        ids = {w['id'] for w in data['words']}
        self.assertTrue(all(set(f['source_ids']) <= ids for f in regions))
        self.assertFalse(data['coverage']['raster_text_read'], 'Title OCR must not claim full-page OCR')

    def test_ocr_unavailable_is_reported_without_inventing_values(self):
        data = {'fields': [], 'coverage': {}}
        with patch('RAG.drawing_ocr.title_block_words', side_effect=ValueError('Windows OCR language pack is missing.')):
            supplement_title_block('fixture.pdf', data)
        answer, regions, result = metadata_answer(data, QUESTION)
        self.assertIn('language pack is missing', answer)
        self.assertFalse(regions)
        self.assertTrue(all(f['value'] is None for f in result['field_results'].values()))


class OCRChatTests(unittest.TestCase):
    setUp = fixtures.Checks.setUp
    tearDown = fixtures.Checks.tearDown
    upload = fixtures.Checks.upload
    send = fixtures.Checks.send
    rows = fixtures.Checks.rows

    def test_unavailable_ocr_cache_is_retried_after_support_is_restored(self):
        file = self.upload('fixture.pdf', alias_pdf(), 'application/pdf')
        ready = extract_page(self.app.documents.path(file['stored_filename']), 1)
        unavailable = copy.deepcopy(ready)
        unavailable['fields'] = []
        unavailable['coverage']['title_block_ocr'] = {'status': 'unavailable', 'reason': 'Install local OCR support.'}
        with patch.object(drawings, 'worker', side_effect=[unavailable, ready]) as work:
            self.send(QUESTION, use_files=True, file_ids=[file['id']])
            self.assertIn('Install local OCR support', self.rows()[-1]['content'])
            self.send(QUESTION, use_files=True, file_ids=[file['id']])
            self.assertIn('TEST-ENG-0001 SHT1', self.rows()[-1]['content'])
        self.assertEqual(work.call_count, 2)

    @unittest.skipUnless(sys.platform == 'win32' and REAL_PDF.is_file(),
                         'Set DRAWING_OUTLINE_FIXTURE to the supplied outlined PDF on Windows')
    def test_supplied_outlined_pdf_chat_and_saved_ocr_evidence(self):
        file = self.upload(REAL_PDF.name, REAL_PDF.read_bytes(), 'application/pdf')
        events = self.send(QUESTION, use_files=True, file_ids=[file['id']])
        self.assertEqual(events[-1]['status'], 'completed', events)
        answer = self.rows()[-1]
        self.assertEqual(''.join(e.get('content', '') for e in events if e['type'] == 'delta'), answer['content'])
        tool = answer['tool_evidence'][0]
        evidence = self.client.get(f'/conversations/{self.cid}/tool-evidence/{tool["id"]}').json()
        results = evidence['result']['field_results']
        self.assertEqual({k: v['value'] for k, v in results.items()}, {
            'project_title': 'NEW LQ & REVAMP AT NQ COMPLEX (NLRNC-RT2) PROJECT',
            'drawing_title': 'PIPING AND INSTRUMENTATION DIAGRAM LQ & TG SPRINKLER SYSTEM LEVEL 1 NQL PLATFORM',
            'project_number': None, 'drawing_number': 'C20001-HS-NQL-PID-2077', 'revision': '1'})
        self.assertEqual(evidence['result']['coverage']['title_block_ocr']['status'], 'completed')
        self.assertTrue(evidence['source_regions'])
        self.assertIn('using OCR', answer['content'])
        self.assertFalse(self.calls, 'Drawing metadata must not depend on chat-model guesses')
        with patch.object(drawings, 'worker', side_effect=AssertionError('Successful OCR should be cached')):
            self.send(QUESTION, use_files=True, file_ids=[file['id']])
        self.assertIn('C20001-HS-NQL-PID-2077', self.rows()[-1]['content'])


if __name__ == '__main__':
    unittest.main()
