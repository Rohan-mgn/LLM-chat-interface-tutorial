"""Serial, snapshot-bound verification; all application databases are fixtures.

Reports child process peak working set (excludes Ollama/browser subprocesses).
Never changes model settings, starts deployment, or approves a human release.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from run_regression import hashes, STAGE


def peak_working_set(process):
    if os.name!='nt':return None
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(k,ctypes.c_size_t) for k in (
            'PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage',
            'QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
    values=Counters();values.cb=ctypes.sizeof(values)
    get=ctypes.windll.psapi.GetProcessMemoryInfo
    get.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    return values.PeakWorkingSetSize if get(int(process._handle),ctypes.byref(values),values.cb) else None


def baseline():
    target=STAGE/'tests/.artifacts/completion-head-baseline'
    target.mkdir(parents=True,exist_ok=False)
    root=STAGE.parent
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    files=subprocess.check_output(['git','ls-tree','-r','--name-only','HEAD','--',STAGE.name],cwd=root,text=True).splitlines()
    manifest={}
    for name in files:
        relative=Path(name).relative_to(STAGE.name)
        if 'results' in relative.parts or relative.suffix not in ('.py','.html','.js','.css','.json','.txt'):continue
        raw=subprocess.check_output(['git','show',f'{commit}:{name}'],cwd=root)
        path=target/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
        manifest[relative.as_posix()]=hashlib.sha256(raw).hexdigest()
    (target/'snapshot.json').write_text(json.dumps({'commit':commit,'source_hashes':manifest,
        'label':'Historical committed baseline; not an independently accepted predecessor'},indent=2),encoding='utf8')
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['baseline','regression','live','browser','performance'],required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--baseline-path',type=Path,help='Verified isolated baseline snapshot for matched performance only.')
    args=parser.parse_args();out=args.output_dir.resolve();out.mkdir(parents=True,exist_ok=False)
    before=hashes();db=STAGE.parent/'data/stage9/chat.db';dbhash=hashlib.sha256(db.read_bytes()).hexdigest()
    def output(name):return str(out/(name+'.json'))
    if args.phase=='baseline':
        old=baseline()
        commands=[('table-before',[str(old/'tests/smoke_table_comparisons.py'),'--live','--output',output('table-before')]),
            ('context-before',[str(old/'tests/smoke_complete_context.py'),'--live','--output',output('context-before')])]
    elif args.phase=='regression':
        commands=[('focused',['tests/run_regression.py','--pattern','check_completion*.py','--pattern','check_review*.py',
            '--pattern','check_drawing*.py',
            '--pattern','check_rag.py','--pattern','check_answer_references.py',
            '--pattern','check_claim_release.py','--pattern','check_table_comparisons.py','--pattern','check_answering.py','--output',output('focused')]),
            ('full',['tests/run_regression.py','--output',output('full')])]
    elif args.phase=='live':
        commands=[('table-development',['tests/smoke_table_comparisons.py','--live','--output',output('table-development')]),
            ('table-historical-regression',['tests/smoke_table_comparisons.py','--live','--cases','tests/table_comparisons_heldout.json','--output',output('table-historical-regression')]),
            ('complete-context',['tests/smoke_complete_context.py','--live','--output',output('complete-context')]),
            ('book',['tests/evaluate_drawing_chat.py','--live','--fixture','tests/book_qa_frozen.json','--output',output('book')]),
            ('drawings',['tests/evaluate_drawing_chat.py','--live','--output',output('drawings')]),
            ('planner',['tests/qualify_planner.py','--live','--output',output('planner')]),
            ('retrieval-historical',['tests/evaluate_rag.py','--live','--split','held_out','--output',output('retrieval-historical')])]
    elif args.phase=='performance':
        old=args.baseline_path.resolve() if args.baseline_path else STAGE/'tests/.artifacts/completion-head-baseline'
        if not (old/'snapshot.json').exists():
            raise ValueError('Create the historical baseline snapshot first.')
        commands=[('baseline',['tests/benchmark_completion.py','--application',str(old),'--output',output('baseline')]),
                  ('candidate',['tests/benchmark_completion.py','--application',str(STAGE),'--output',output('candidate')])]
    else:
        commands=[(name,['tests/check_browser.py','--temp-fixtures',*flags]) for name,flags in
                  [('chat',[]),('attachments',['--files']),('drawings',['--drawings']),('scrolling',['--responses']),
                   ('composer',['--composer-buttons']),('reviewer',['--reviewer'])]]
    report={'version':1,'phase':args.phase,'source_hashes':before,'database_before':dbhash,'commands':[],
        'inference_concurrency':'Commands run sequentially; no second inference workload launched by this harness',
        'cache_conditions':('Benchmark explicitly unloads llama3.2:3b before cold probes; repeats warm. OS cache uncontrolled.'
            if args.phase=='performance' else 'Ollama not unloaded; initial cache state unknown, subsequent calls warm. No cold-start performance claim.'),
        'memory_scope':'Sampled child-process peak working set only; excludes Ollama and browser children',
        'human_acceptance':{'general':'Pending','real_pid':'Pending','release_owner':'Pending'}}
    def save():
        (out/'commands.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    save()
    for name,arguments in commands:
        if hashes()!=before:raise RuntimeError('Candidate source changed during final verification')
        command=[sys.executable,'-B',*arguments];started=time.perf_counter();peak=None
        print('START',name,flush=True)
        with (out/(name+'.log')).open('w',encoding='utf8') as log:
            process=subprocess.Popen(command,cwd=STAGE,stdout=log,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            while process.poll() is None:
                value=peak_working_set(process)
                if value is not None:peak=max(peak or 0,value)
                time.sleep(.5)
        report['commands'].append({'name':name,'command':command,'exit_code':process.returncode,
            'seconds':round(time.perf_counter()-started,3),'peak_working_set_bytes':peak,
            'sources_unchanged':hashes()==before})
        save();print('END',name,process.returncode,flush=True)
    report.update(complete=True,sources_unchanged=hashes()==before,database_unchanged=hashlib.sha256(db.read_bytes()).hexdigest()==dbhash)
    save()
    if not report['sources_unchanged'] or not report['database_unchanged'] or any(c['exit_code'] for c in report['commands']):raise SystemExit(1)


if __name__=='__main__':main()
