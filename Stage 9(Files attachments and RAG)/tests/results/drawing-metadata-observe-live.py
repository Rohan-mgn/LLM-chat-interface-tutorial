"""Read-only confirmation of the application's successful retry; no live writes."""
import hashlib
import json
from pathlib import Path
import sqlite3

stage = Path(__file__).resolve().parents[2]
path = stage.parent / 'data/stage9/chat.db'
before = hashlib.sha256(path.read_bytes()).hexdigest()
with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
    db.execute('PRAGMA query_only=ON')
    db.row_factory = sqlite3.Row
    row = db.execute('SELECT m.id,m.status,m.content,r.details FROM messages m JOIN rag_runs r ON r.message_id=m.id ORDER BY m.id DESC LIMIT 1').fetchone()
    trace = json.loads(row['details'])
    assert trace['route'] == 'DRAWING_METADATA' and row['status'] == 'completed'
    tools = [json.loads(r[0]) for r in db.execute('SELECT data FROM tool_runs WHERE message_id=? ORDER BY ordinal', (row['id'],))]
    fields = [{'filename': t['filename'], 'values': {k: v['value'] for k, v in t['result']['field_results'].items()}} for t in tools]
    storage = dict(db.execute('SELECT * FROM vector_control').fetchone())
after = hashlib.sha256(path.read_bytes()).hexdigest()
assert before == after, 'Database changed during read-only inspection'
assert len(fields) == 3 and all(len(f['values']) == 5 and all(f['values'].values()) for f in fields)
assert trace['model_call_count'] == 0
report = {'message_id': row['id'], 'status': row['status'], 'question': trace['original_query'],
          'answer_sha256': hashlib.sha256(row['content'].encode()).hexdigest(),
          'fields': fields, 'model_call_count': trace['model_call_count'], 'storage': storage,
          'database_sha256': after, 'unchanged_during_read_only_inspection': True,
          'provenance': 'Observed an application retry after isolated verification began. This workflow did not create or retry this live message.'}
with (stage / 'tests/results/drawing-metadata-live-observation.json').open('x', encoding='utf-8') as stream:
    json.dump(report, stream, indent=2)
print('Read-only observation: completed live retry, three PDFs, all five fields, no model calls.')
