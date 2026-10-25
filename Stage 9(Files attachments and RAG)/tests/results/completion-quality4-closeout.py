"""Reconcile completed quality4 evidence without changing runtime or live data."""
import datetime
import hashlib
import json
from pathlib import Path
import sys

stage = Path(__file__).resolve().parents[2]
results = stage / 'tests/results'
sys.path.insert(0, str(stage / 'tests'))
from completion_manifest import manifest

def read(name):
    return json.loads((results / name).read_text(encoding='utf-8'))

candidate = read('completion-quality4-final-candidate-manifest.json')
entry = read('completion-quality4-baseline-manifest.json')
phases = {}
checks = {}
for phase in ('regression', 'browser', 'live', 'performance', 'qa-performance'):
    d = read(f'completion-quality4-final-{phase}/commands.json')
    phases[phase] = d
    checks[phase+'_complete'] = d.get('complete', False) and all(c['exit_code']==0 for c in d['commands'])
    checks[phase+'_unchanged'] = d.get('sources_unchanged', False) and d.get('database_unchanged', False)
    checks[phase+'_snapshot'] = d['source_hashes']==candidate['source_hashes']
for name in ('focused', 'full'):
    d = read(f'completion-quality4-final-regression/{name}.json')
    checks[name+'_passed'] = d['successful'] and not d['failures'] and not d['errors']
    checks[name+'_snapshot'] = d['sources_unchanged'] and d['source_hashes']==candidate['source_hashes']
assert all(checks.values()), checks
after = manifest()
for key in ('source_hashes', 'database_sha256', 'models', 'settings', 'effective_frozen_settings', 'dependencies'):
    checks[key] = after[key]==candidate[key]
for key in ('database_sha256', 'models', 'settings', 'effective_frozen_settings', 'dependencies'):
    checks['entry_'+key] = after[key]==entry[key]
before = read('completion-quality3-verified-live/retrieval-historical.json')
live = read('completion-quality4-final-live/retrieval-historical.json')
checks['released_equals_persisted'] = all(c['released_equals_persisted'] and not c['errors'] for c in live['cases'])
for side in ('baseline', 'candidate'):
    d=read(f'completion-quality4-final-qa-performance/{side}.json')
    checks[side+'_qa'] = d['complete'] and d['sources_unchanged'] and all(c['released_equals_persisted'] and not c['errors'] for c in d['rows'])
assert all(checks.values()), checks
with (results/'completion-quality4-final-manifest.json').open('x', encoding='utf-8') as f:
    json.dump(after, f, indent=2)
misses=[{'id':c['id'], 'metrics':{k:c[k] for k in ('hit_at_k','answer_fact_terms','abstention_correct') if c.get(k) is not None and c[k]<1}}
        for c in live['cases'] if any(c.get(k) is not None and c[k]<1 for k in ('hit_at_k','answer_fact_terms','abstention_correct'))]
artifacts=[p for phase in phases for p in (results/f'completion-quality4-final-{phase}').glob('*.json') if '.progress.' not in p.name]
report={'created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'checks':checks,
        'all_closeout_checks_passed':all(checks.values()), 'remaining_metric_misses':misses,
        'before':before['overall'], 'after':live['overall'], 'human_acceptance':after['human_acceptance'],
        'artifact_sha256':{str(p.relative_to(stage)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts},
        'qualification':'Engineering checks passed; automated general quality and planner remain Not Qualified; human gates Pending.'}
with (results/'completion-quality4-final-validation.json').open('x', encoding='utf-8') as f:
    json.dump(report, f, indent=2)
print('Closeout:',len(checks),'checks passed; remaining metric misses:',misses)

focused=read('completion-quality4-final-regression/focused.json')
full=read('completion-quality4-final-regression/full.json')
planner=read('completion-quality4-final-live/planner.json')['summary']
changes=read('completion-quality4-final-source-changes.json')['source_changes']
