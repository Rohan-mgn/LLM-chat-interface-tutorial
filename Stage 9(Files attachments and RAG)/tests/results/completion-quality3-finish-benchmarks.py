"""Wait for isolated verification, then run matched benchmarks without overlap."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

stage = Path(__file__).resolve().parents[2]
results = stage / 'tests/results'
sys.path.insert(0, str(stage / 'tests'))
from run_regression import hashes

candidate = json.loads((results / 'completion-quality3-candidate-manifest.json').read_text())
database = stage.parent / 'data/stage9/chat.db'
deadline = time.monotonic() + 7200
for phase in ('regression', 'browser', 'live', 'drawing-retry'):
    path = results / ('completion-quality3-verified-' + phase) / 'commands.json'
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError('Verification did not finish; benchmarks not run')
        if hashes() != candidate['source_hashes']:
            raise RuntimeError('Candidate changed while waiting')
        try:
            report = json.loads(path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            report = {}
        if report.get('complete'):
            assert report['sources_unchanged'] and report['database_unchanged']
            assert all(c['exit_code'] == 0 for c in report['commands']), phase
            break
        time.sleep(5)
    print('Verified prerequisite', phase, flush=True)

out = results / 'completion-quality3-verified-qa-performance'
out.mkdir(exist_ok=False)
report = {'complete': False, 'commands': [], 'source_hashes': hashes(),
          'database_before': hashlib.sha256(database.read_bytes()).hexdigest()}

def save():
    (out / 'commands.json').write_text(json.dumps(report, indent=2), encoding='utf-8')

commands = [('summary-performance', ['tests/verify_completion.py', '--phase', 'performance',
    '--baseline-path', 'tests/.artifacts/completion-quality3-baseline',
    '--output-dir', 'tests/results/completion-quality3-verified-performance'])]
for side, app, manifest in (
    ('baseline', 'tests/.artifacts/completion-quality3-baseline', 'tests/.artifacts/completion-quality3-baseline/snapshot.json'),
    ('candidate', '.', 'tests/results/completion-quality3-candidate-manifest.json')):
    commands.append((side, ['tests/results/completion-quality3-benchmark-qa.py',
        '--application', app, '--manifest', manifest, '--output', str(out / (side+'.json'))]))
save()
for name, args in commands:
    assert hashes() == candidate['source_hashes']
    command = [sys.executable, '-B', *args]
    started = time.monotonic()
    with (out / (name+'.log')).open('w', encoding='utf-8') as log:
        code = subprocess.run(command, cwd=stage, stdout=log, stderr=subprocess.STDOUT).returncode
    report['commands'].append({'name': name, 'command': command, 'exit_code': code,
                               'seconds': round(time.monotonic()-started, 3)})
    save()
    print(name, 'exit', code, flush=True)
    if code:
        raise SystemExit(code)
report.update(complete=True, sources_unchanged=hashes()==candidate['source_hashes'],
              database_unchanged=hashlib.sha256(database.read_bytes()).hexdigest()==report['database_before'])
save()
assert report['sources_unchanged'] and report['database_unchanged']
