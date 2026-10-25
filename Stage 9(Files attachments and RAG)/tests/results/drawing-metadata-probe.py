"""Capture the exact reported request through an isolated chat on a Selector loop."""
import hashlib
import json
from pathlib import Path
import sys
import time

stage = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(stage / 'tests'))
from check_drawing_metadata import MetadataChatTests, QUESTION
from run_regression import hashes

result_path = stage / 'tests/results/drawing-metadata-response.json'
assert not result_path.exists()
candidate = json.loads((stage / 'tests/results/drawing-metadata-candidate.json').read_text())
assert hashes() == candidate['source_hashes']
database = stage.parent / 'data/stage9/chat.db'
before = hashlib.sha256(database.read_bytes()).hexdigest()
fixture = MetadataChatTests()
fixture.setUp()
try:
    files = [fixture.upload(f'page_{n}.pdf', (stage.parent / f'Docs/page_{n}.pdf').read_bytes(), 'application/pdf')
             for n in (13, 14, 15)]
    started = time.perf_counter()
    events = fixture.send(QUESTION, use_files=True, file_ids=[f['id'] for f in files])
    seconds = time.perf_counter() - started
    answer = fixture.rows()[-1]
    evidence = [fixture.client.get(f'/conversations/{fixture.cid}/tool-evidence/{t["id"]}').json()
                for t in answer['tool_evidence']]
    report = {
        'question': QUESTION, 'status': events[-1]['status'], 'answer': answer['content'],
        'seconds': round(seconds, 3), 'sources': [{k: f[k] for k in ('original_filename', 'sha256')} for f in files],
        'tool_evidence': evidence, 'errors': [e for e in events if e['type'] == 'error'],
        'released_equals_persisted': ''.join(e.get('content', '') for e in events if e['type'] == 'delta') == answer['content'],
        'answering_model_calls': len(fixture.calls), 'source_hashes': hashes(),
        'setup': 'Isolated database; real native PDFs/worker; Windows Selector loop; fixture embeddings; no answering-model generation.',
        'qualification': 'Development reproduction, not independent P&ID acceptance.'
    }
finally:
    fixture.tearDown()
report['database_unchanged'] = hashlib.sha256(database.read_bytes()).hexdigest() == before
report['sources_unchanged'] = hashes() == candidate['source_hashes']
assert report['status'] == 'completed' and not report['errors'] and report['released_equals_persisted']
assert report['database_unchanged'] and report['sources_unchanged'] and report['answering_model_calls'] == 0
with result_path.open('x', encoding='utf-8') as stream:
    json.dump(report, stream, indent=2)
print('Exact question completed:', len(evidence), 'PDFs;', report['seconds'], 'seconds; zero answering-model calls.')
