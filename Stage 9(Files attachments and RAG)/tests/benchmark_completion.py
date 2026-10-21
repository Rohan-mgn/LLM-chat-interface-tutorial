"""Matched development probes with explicitly unloaded/warm llama3.2:3b.

Run serially, with no other inference job. Does not change persistent settings.
Unloaded means model residency only, not a flushed filesystem or OS cache.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys


def own_peak():
    if os.name != 'nt':
        return None
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ('peak', 'working', 'poolpeak', 'pool',
                'nonpagedpeak', 'nonpaged', 'pagefile', 'pagefilepeak')]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    get = ctypes.windll.psapi.GetProcessMemoryInfo
    get.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    return counters.peak if get(current(), ctypes.byref(counters), counters.cb) else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--application', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Use a new immutable report path.')
    app = args.application.resolve()
    sys.path.insert(0, str(app / 'tests'))
    sys.path.insert(0, str(app))
    from smoke_complete_context import CASES, run
    import ollama
    client = ollama.Client(timeout=30)
    models = {m['model']: m['digest'] for m in client.list()['models']}
    if 'llama3.2:3b' not in models:
        raise RuntimeError('Required existing model unavailable; no download.')
    files = [*app.glob('RAG/*.py'), app / 'main.py', app / 'tests/smoke_complete_context.py']
    hashes = lambda: {p.relative_to(app).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    before = hashes()
    report = {'version': 1, 'cohort': 'Two exposed development summary fixtures, direct strategy only',
        'source_hashes': before, 'model': 'llama3.2:3b', 'model_digest': models['llama3.2:3b'],
        'cache_definition': 'cold: model explicitly unloaded; OS/filesystem caches uncontrolled. warm: immediate repeat.',
        'p95': None, 'p95_reason': 'Insufficient sample (two cases per cache condition)',
        'memory_scope': 'Benchmark Python process lifetime peak working set; resident model sizes from Ollama, not GPU/OS peak',
        'rows': [], 'complete': False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        client.generate(model='llama3.2:3b', keep_alive=0)
        if any(m['model'] == 'llama3.2:3b' for m in client.ps()['models']):
            raise RuntimeError('Model remains resident; cold condition not established.')
        for condition in ('cold', 'warm'):
            row = run(case, True)
            row.update(cache_condition=condition, document=case['document'],
                       python_process_lifetime_peak_bytes=own_peak(),
                       model_residency=[{'name': m['model'], 'size': m['size'], 'size_vram': m['size_vram']}
                                        for m in client.ps()['models'] if m['model'] == 'llama3.2:3b'])
            report['rows'].append(row)
            args.output.write_text(json.dumps(report, indent=2), encoding='utf8')
            print(case['id'], condition, row['seconds'], row['status']['status'], flush=True)
    report.update(complete=True, sources_unchanged=before == hashes())
    args.output.write_text(json.dumps(report, indent=2), encoding='utf8')
    if not report['sources_unchanged'] or any(r['status']['status'] != 'completed' for r in report['rows']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
