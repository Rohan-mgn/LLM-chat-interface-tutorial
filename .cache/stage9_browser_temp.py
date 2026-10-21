"""Diagnostic adapter: unchanged browser assertions, temporary fixture storage."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

root=Path(__file__).resolve().parents[1]
stage=root/'Stage 9(Files attachments and RAG)'
spec=importlib.util.spec_from_file_location('browser_temp_harness',stage/'tests/check_browser.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
temporary=Path(tempfile.mkdtemp(prefix='stage9-browser-fixture-')).resolve()
shutil.copytree(stage/'static',temporary/'static')
module.STAGE=temporary
# ROOT/TESTS retain the original checked-in harness helpers and JavaScript.
sys.argv=[str(stage/'tests/check_browser.py'),'--application',str(stage),'--keep-artifacts']
report={'version':1,'adapter_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'application':str(stage),'fixture_root':str(temporary),'assertions_and_deadline':'unchanged',
    'reason':'Diagnose timeouts under concurrent workspace filesystem load; no production data or deployment change'}
started=time.perf_counter()
try:
    module.main();report['status']='Passed'
except Exception as error:
    report.update(status='Failed',error=str(error));raise
finally:
    report['seconds']=time.perf_counter()-started
    (stage/'tests/results/completion-browser-temp-diagnostic.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report),flush=True)
