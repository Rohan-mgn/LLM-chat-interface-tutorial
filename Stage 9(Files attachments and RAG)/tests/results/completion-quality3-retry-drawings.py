"""Retry only the native drawing measurement affected by sandbox permissions."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

stage=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(stage/'tests'))
from run_regression import hashes
results=stage/'tests/results'
expected=json.loads((results/'completion-quality3-candidate-manifest.json').read_text())['source_hashes']
deadline=time.monotonic()+3600
while True:
    assert hashes()==expected
    d=json.loads((results/'completion-quality3-verified-live/commands.json').read_text())
    if d.get('complete'):
        break
    if time.monotonic()>deadline:
        raise TimeoutError('Live workload has not completed')
    time.sleep(5)
out=results/'completion-quality3-verified-drawing-retry'
out.mkdir(exist_ok=False)
database=stage.parent/'data/stage9/chat.db'
before=hashlib.sha256(database.read_bytes()).hexdigest()
command=[sys.executable,'-B','tests/evaluate_drawing_chat.py','--live','--output',str(out/'drawings.json')]
with (out/'drawings.log').open('w',encoding='utf-8') as log:
    code=subprocess.run(command,cwd=stage,stdout=log,stderr=subprocess.STDOUT).returncode
report={'complete':True,'commands':[{'name':'drawings','command':command,'exit_code':code}],
    'source_hashes':expected,'sources_unchanged':hashes()==expected,'database_before':before,
    'database_unchanged':hashlib.sha256(database.read_bytes()).hexdigest()==before,
    'reason':'Retry of native drawing PermissionError in sandbox; original results retained'}
(out/'commands.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
assert code==0 and report['sources_unchanged'] and report['database_unchanged']
d=json.loads((out/'drawings.json').read_text())
print('Drawing retry:',d['passed'],'/',d['total'])
assert d['passed']==d['total']
