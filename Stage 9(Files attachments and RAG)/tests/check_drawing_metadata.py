"""Real metadata requests and Windows server-loop worker regressions."""
import asyncio
from contextlib import closing
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
import check_rag as fixtures
from check_drawing_analysis import drawing
from RAG.drawing_chat import metadata_answer
from RAG.drawing_extract import extract_page, VERSION
from RAG.drawing_geometry import contains
from RAG.drawings import worker
from RAG import drawings

STAGE = Path(__file__).resolve().parents[1]
QUESTION = 'What is the PROJECT name, DRAWING TITLE,PROJECT NO,DRAWING NO, and REV\nof all these pdfs'
REAL_PDFS = Path(os.environ.get('DRAWING_FIXTURE_DIR', STAGE.parent / 'Docs'))


def metadata_pdf(number='TEST-ENG-0001 SHT1', duplicate=False):
    """Independent ruled title block with optional overprinted text."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    page = writer.add_blank_page(width=800, height=450)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                             NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    lines = '20 20 760 180 re S 20 60 m 780 60 l S 20 100 m 780 100 l S 20 150 m 780 150 l S 240 20 m 240 100 l S 700 20 m 700 100 l S\n'
    values = [(30, 185, 'PROJECT:'), (30, 165, 'EXAMPLE PROGRAM'),
              (30, 135, 'DRAWING TITLE:'), (30, 112, 'PRIMARY PRIMARY PROCESS'),
              (30, 80, 'PROJECT NO.'), (30, 40, 'P-42'),
              (250, 80, 'DRAWING NO.'), (250, 40, number),
              (710, 80, 'REV.'), (710, 40, '02'),
              (30, 300, 'External reference OTHER-9999 SHT9')]
    text = ''.join(f'BT /F1 10 Tf {x} {y} Td ({value}) Tj ET\n' for x, y, value in values)
    stream = DecodedStreamObject()
    stream.set_data((lines + text * (2 if duplicate else 1)).encode())
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


class NativeMetadataTests(unittest.TestCase):
    def extract(self, payload):
        with tempfile.TemporaryDirectory(dir=STAGE / 'tests/.artifacts') as root:
            path = Path(root) / 'title.pdf'
            path.write_bytes(payload)
            return extract_page(path, 1)

    def test_overprinted_glyphs_do_not_duplicate_fields_or_erase_repeated_words(self):
        data = self.extract(metadata_pdf(duplicate=True))
        answer, _, details = metadata_answer(data, QUESTION)
        self.assertEqual({k: v['value'] for k, v in details['field_results'].items()}, {
            'project_title': 'EXAMPLE PROGRAM', 'drawing_title': 'PRIMARY PRIMARY PROCESS',
            'project_number': 'P-42', 'drawing_number': 'TEST-ENG-0001 SHT1', 'revision': '02'})
        self.assertNotIn('unresolved', answer)

    def test_sheet_suffix_and_its_evidence_stay_in_the_drawing_number_cell(self):
        for suffix in ('', ' SHT1', ' SHT2', ' SHT 12', ' SHEET 2'):
            with self.subTest(suffix=suffix):
                number = 'TEST-ENG-0001' + suffix
                data = self.extract(metadata_pdf(number))
                field = next(f for f in data['fields'] if f['key'] == 'drawing_number')
                self.assertEqual(field['value'], number)
                source_words = [w for w in data['words'] if w['id'] in field['source_ids'] and w['text'] not in ('DRAWING', 'NO.')]
                self.assertEqual(' '.join(w['text'] for w in source_words), number)
                self.assertTrue(all(contains(field['bbox'], w['bbox'], .01) for w in source_words))
                self.assertNotIn('02', [w['text'] for w in source_words])

    def test_conflicting_sheet_suffixes_remain_unresolved(self):
        data = self.extract(metadata_pdf('TEST-ENG-0001 SHT1 SHT2'))
        _, _, details = metadata_answer(data, 'What is the DRAWING NO?')
        self.assertIsNone(details['value'])


class MetadataTests(unittest.TestCase):
    def test_project_number_is_a_distinct_requested_field(self):
        fields = [{'key': key, 'value': value, 'status': 'observed', 'bbox': [0, 0, 10, 10]}
                  for key, value in [('project_title', 'Example project'), ('project_number', 'P-42')]]
        answer, regions, details = metadata_answer({'fields': fields}, 'What is the PROJECT NO?')
        self.assertEqual(details['field'], 'project_number')
        self.assertIn('P-42', answer)
        self.assertNotIn('Example project', answer)

    def test_missing_and_conflicting_metadata_are_not_invented(self):
        fields = [{'key': 'project_number', 'value': value, 'status': 'observed', 'bbox': [0, 0, 10, 10]}
                  for value in ('P-42', 'P-43')]
        answer, regions, details = metadata_answer({'fields': fields}, QUESTION)
        self.assertEqual(len(details['field_results']), 5)
        self.assertTrue(all(r['value'] is None for r in details['field_results'].values()))
        self.assertFalse(regions)
        self.assertNotIn('**P-', answer)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows Selector server-loop regression')
    def test_native_worker_supports_windows_selector_loop(self):
        with tempfile.TemporaryDirectory(dir=STAGE / 'tests/.artifacts') as root:
            path = Path(root) / 'drawing.pdf'
            path.write_bytes(drawing())
            loop = asyncio.SelectorEventLoop()
            try:
                data = loop.run_until_complete(worker({'operation': 'extract', 'path': str(path), 'page': 1}))
            finally:
                loop.close()
        self.assertIn('TEST-ENG-0001', [f['value'] for f in data['fields']])


class MetadataChatTests(unittest.TestCase):
    tearDown = fixtures.Checks.tearDown
    upload = fixtures.Checks.upload
    send = fixtures.Checks.send
    rows = fixtures.Checks.rows

    def setUp(self):
        # Uvicorn's Windows subprocess/reload mode uses a Selector loop; the
        # ordinary TestClient default otherwise misses its missing pipe support.
        options = {'loop_factory': asyncio.SelectorEventLoop} if sys.platform == 'win32' else {}
        with patch.object(fixtures, 'TestClient', side_effect=lambda app: TestClient(app, backend_options=options)):
            fixtures.Checks.setUp(self)

    def test_exact_five_field_request_for_three_real_pdfs(self):
        files = [self.upload(f'page_{n}.pdf', (STAGE.parent / f'Docs/page_{n}.pdf').read_bytes(), 'application/pdf')
                 for n in (13, 14, 15)]
        events = self.send(QUESTION, use_files=True, file_ids=[f['id'] for f in files])
        self.assertEqual(events[-1]['status'], 'completed', events)
        answer = self.rows()[-1]
        self.assertEqual(''.join(e.get('content', '') for e in events if e['type'] == 'delta'), answer['content'])
        self.assertEqual(len(answer['tool_evidence']), 3)
        expected = [('000007', '04', 'SODA ASH PREPARATION'),
                    ('000008', '04', 'REACTOR, RETENTION & FLOCCULANT TANK'),
                    ('000009', '02', 'REACTOR & RETENTION TANK')]
        for tool, file, (suffix, revision, title) in zip(answer['tool_evidence'], files, expected):
            evidence = self.client.get(f'/conversations/{self.cid}/tool-evidence/{tool["id"]}').json()
            self.assertEqual(evidence['file_id'], file['id'])
            results = evidence['result']['field_results']
            self.assertEqual(set(results), {'project_title', 'drawing_title', 'project_number', 'drawing_number', 'revision'})
            self.assertEqual(results['project_number']['value'], 'GP3201')
            self.assertEqual(results['drawing_number']['value'], 'GP3201-G41-PA081-' + suffix)
            self.assertEqual(results['revision']['value'], revision)
            self.assertEqual(results['project_title']['value'], 'VINYLS PROGRAM CHLOR ALKALI (1035 KTA CHLORINE)')
            self.assertIn(title, results['drawing_title']['value'])
            self.assertTrue(evidence['source_regions'])
        self.assertFalse(self.calls, 'Native metadata must not depend on an Ollama answer')

    def test_all_selected_files_override_previous_single_drawing_scope(self):
        first = self.upload('first.pdf', drawing(), 'application/pdf')
        second = self.upload('second.pdf', drawing().replace(b'TEST-ENG-0001', b'TEST-ENG-0002'), 'application/pdf')
        ids = [first['id'], second['id']]
        self.send('What is the revision of first.pdf?', use_files=True, file_ids=ids)
        events = self.send(QUESTION, use_files=True, file_ids=ids)
        self.assertEqual(events[-1]['status'], 'completed', events)
        answer = self.rows()[-1]
        self.assertEqual(len(answer['tool_evidence']), 2)
        self.assertIn('TEST-ENG-0001', answer['content'])
        self.assertIn('TEST-ENG-0002', answer['content'])
        self.assertIn('project number is unresolved', answer['content'])

    def test_old_extraction_cache_is_rebuilt_and_new_cache_is_reused(self):
        file = self.upload('overprint.pdf', metadata_pdf(duplicate=True), 'application/pdf')
        with closing(self.app.get_connection()) as db, db:
            # This old artifact intentionally cannot load: the new extractor
            # must ignore it, without deleting saved historical evidence.
            db.execute('INSERT INTO drawing_runs VALUES(?,?,?,?,?,?,?)',
                       ('old-metadata', file['id'], file['sha256'], 1, 'drawing-native-v4', 'ready', '{}'))
        self.send(QUESTION, use_files=True, file_ids=[file['id']])
        self.assertIn('TEST-ENG-0001 SHT1', self.rows()[-1]['content'])
        with closing(self.app.get_connection()) as db:
            versions = {r[0] for r in db.execute('SELECT version FROM drawing_runs WHERE file_id=?', (file['id'],))}
        self.assertEqual(versions, {'drawing-native-v4', VERSION})
        with patch.object(drawings, 'worker', side_effect=AssertionError('Current cache should be reused')):
            self.send(QUESTION, use_files=True, file_ids=[file['id']])
        self.assertIn('TEST-ENG-0001 SHT1', self.rows()[-1]['content'])

    @unittest.skipUnless(all((REAL_PDFS / f'page_{n}.pdf').is_file() for n in (18, 20, 21, 22, 23)),
                         'Set DRAWING_FIXTURE_DIR to the supplied PDF directory')
    def test_supplied_overprint_and_sheet_numbers_in_saved_chat_evidence(self):
        for n, number, rev in ((18, '000012', '02'), (20, '000014 SHT1', '03'),
                               (21, '000014 SHT2', '03'), (22, '000015 SHT1', '03'),
                               (23, '000015 SHT2', '03')):
            with self.subTest(pdf=n):
                file = self.upload(f'page_{n}.pdf', (REAL_PDFS / f'page_{n}.pdf').read_bytes(), 'application/pdf')
                events = self.send(QUESTION, use_files=True, file_ids=[file['id']])
                self.assertEqual(events[-1]['status'], 'completed', events)
                answer = self.rows()[-1]
                self.assertEqual(''.join(e.get('content', '') for e in events if e['type'] == 'delta'), answer['content'])
                self.assertIn('GP3201-G41-PA081-' + number, answer['content'])
                tool = answer['tool_evidence'][0]
                evidence = self.client.get(f'/conversations/{self.cid}/tool-evidence/{tool["id"]}').json()
                fields = evidence['result']['field_results']
                self.assertEqual(fields['drawing_number']['value'], 'GP3201-G41-PA081-' + number)
                self.assertEqual(fields['project_number']['value'], 'GP3201')
                self.assertEqual(fields['revision']['value'], rev)
                self.assertTrue(evidence['source_regions'])
                if n == 18:
                    self.assertEqual(fields['project_title']['value'], 'VINYLS PROGRAM CHLOR ALKALI (1035 KTA CHLORINE)')
                    self.assertEqual(fields['drawing_title']['value'], 'PIPING AND INSTRUMENTATION DIAGRAM FOR PRIMARY BRINE PURIFICATION-12 (BRINE CLARIFIER)')
        self.assertFalse(self.calls, 'Metadata comes from the PDF, not model guesses')

    def test_metadata_and_dimension_request_retains_both_operations(self):
        from check_drawing_safety import dimension_pdf
        file = self.upload('equipment.pdf', dimension_pdf(), 'application/pdf')
        events = self.send('What is the PROJECT NO and height of T-101 in equipment.pdf?',
                           use_files=True, file_ids=[file['id']])
        self.assertEqual(events[-1]['status'], 'completed', events)
        answer = self.rows()[-1]
        self.assertEqual(len(answer['tool_evidence']), 2)
        self.assertIn('2500 mm', answer['content'])
        self.assertIn('project number is unresolved', answer['content'])


class WorkerLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_repeated_cancellation_reaps_before_releasing_slot(self):
        entered, killed, drain = threading.Event(), threading.Event(), threading.Event()
        process = Mock()
        process.poll.return_value = None
        def kill():
            process.poll.return_value = -9
            process.returncode = -9
            killed.set()
        def communicate(payload, timeout):
            self.assertEqual(timeout, 30)
            self.assertTrue(limiter.called, 'OS limits must precede sending PDF input')
            entered.set()
            self.assertTrue(killed.wait(5))
            self.assertTrue(drain.wait(5))
            return b'{"result":{}}', b''
        process.kill.side_effect = kill
        process.communicate.side_effect = communicate
        with patch.object(drawings.subprocess, 'Popen', return_value=process), \
                patch('RAG.parser_limits.ParserLimit') as limiter:
            task = asyncio.create_task(worker({'operation': 'extract', 'path': 'synthetic', 'page': 1}))
            self.assertTrue(await asyncio.to_thread(entered.wait, 5))
            task.cancel()
            self.assertTrue(await asyncio.to_thread(killed.wait, 5))
            task.cancel()
            acquired = drawings.SLOT.acquire(False)
            if acquired:drawings.SLOT.release()
            drain.set()
            with self.assertRaises(asyncio.CancelledError):await task
            self.assertFalse(acquired, 'Do not overlap workers while draining the cancelled process')
            limiter.return_value.close.assert_called_once()
            self.assertTrue(drawings.SLOT.acquire(False))
            drawings.SLOT.release()

    async def test_timeout_kills_child_and_preserves_worker_deadline(self):
        process = Mock()
        process.poll.return_value = None
        process.kill.side_effect = lambda: setattr(process.poll, 'return_value', -9)
        process.communicate.side_effect = [drawings.subprocess.TimeoutExpired('fixture', 30), (b'', b'')]
        with patch.object(drawings.subprocess, 'Popen', return_value=process), \
                patch('RAG.parser_limits.ParserLimit') as limiter:
            with self.assertRaises(TimeoutError):
                await worker({'operation': 'extract', 'path': 'synthetic', 'page': 1})
            self.assertEqual(process.communicate.call_args_list[0].kwargs, {'timeout': 30})
            process.kill.assert_called_once()
            limiter.return_value.close.assert_called_once()

    async def test_oversized_request_does_not_launch_a_worker(self):
        with patch.object(drawings.subprocess, 'Popen') as launch:
            with self.assertRaises(ValueError):await worker({'path': 'x' * 65537})
            launch.assert_not_called()

    async def test_resource_boundary_failure_kills_before_sending_input(self):
        process = Mock()
        process.poll.return_value = None
        process.kill.side_effect = lambda: setattr(process.poll, 'return_value', -9)
        with patch.object(drawings.subprocess, 'Popen', return_value=process), \
                patch('RAG.parser_limits.ParserLimit', side_effect=ValueError('Cannot enforce limits')):
            with self.assertRaisesRegex(ValueError, 'Cannot enforce limits'):
                await worker({'operation': 'extract', 'path': 'synthetic', 'page': 1})
            process.kill.assert_called_once()
            process.communicate.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
