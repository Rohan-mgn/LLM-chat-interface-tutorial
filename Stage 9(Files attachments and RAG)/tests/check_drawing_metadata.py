"""Real metadata requests and Windows server-loop worker regressions."""
import asyncio
import json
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
from RAG.drawings import worker
from RAG import drawings

STAGE = Path(__file__).resolve().parents[1]
QUESTION = 'What is the PROJECT name, DRAWING TITLE,PROJECT NO,DRAWING NO, and REV\nof all these pdfs'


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
