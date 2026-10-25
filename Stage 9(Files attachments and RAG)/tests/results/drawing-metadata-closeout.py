"""Publish only completed verification of the user's metadata-request fix."""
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

entry = read('drawing-metadata-entry.json')
candidate = read('drawing-metadata-candidate.json')
checks = {}
live = read('drawing-metadata-live-observation.json')
for phase, count in (('regression', 2), ('browser', 6)):
    d = read(f'drawing-metadata-final-{phase}/commands.json')
    checks[phase] = d.get('complete') and len(d['commands']) == count and all(c['exit_code'] == 0 for c in d['commands'])
    checks[phase + '_snapshot'] = d['sources_unchanged'] and d['source_hashes'] == candidate['source_hashes']
    checks[phase + '_database'] = d['database_unchanged']
focused = read('drawing-metadata-final-regression/focused.json')
full = read('drawing-metadata-final-regression/full.json')
for name, d in (('focused', focused), ('full', full)):
    checks[name] = d['successful'] and not (d['failures'] or d['errors'] or d['skipped']) and d['sources_unchanged']
probe = read('drawing-metadata-response.json')
checks['exact_request'] = (probe['status'] == 'completed' and not probe['errors'] and probe['answering_model_calls'] == 0
                           and probe['released_equals_persisted'] and probe['sources_unchanged'] and probe['database_unchanged'])
assert all(v for k, v in checks.items() if k != 'regression_database'), checks
final = manifest()
checks['final_snapshot'] = final['source_hashes'] == candidate['source_hashes']
for key in ('database_sha256', 'models', 'settings', 'effective_frozen_settings', 'dependencies'):
    checks[key] = final[key] == candidate[key] == entry[key]
checks['storage_activation_unchanged'] = json.loads(json.dumps(final['storage_state'])) == entry['storage_state']
checks['current_database_matches_read_only_observation'] = final['database_sha256'] == live['database_sha256']
database_guards = {'regression_database', 'database_sha256'}
engineering_passed = all(v for k, v in checks.items() if k not in database_guards)
assert engineering_passed, checks
changes = [{'path': p.replace('\\', '/'), 'before_sha256': entry['source_hashes'].get(p), 'after_sha256': h}
           for p, h in final['source_hashes'].items() if entry['source_hashes'].get(p) != h]
validation = {'checks': checks, 'all_passed': all(checks.values()), 'engineering_passed': engineering_passed,
              'database_guard_status': 'Not met: an application retry completed during verification; original failed hash guards are retained.',
              'database_before': entry['database_sha256'], 'database_after': final['database_sha256'],
              'live_observation': 'drawing-metadata-live-observation.json', 'source_changes': changes,
              'human_acceptance': final['human_acceptance'], 'scope': 'Metadata request and native-worker compatibility; no general quality promotion.'}
for name, d in (('drawing-metadata-final-manifest.json', final), ('drawing-metadata-validation.json', validation)):
    with (results / name).open('x', encoding='utf-8') as stream:json.dump(d, stream, indent=2)

lines = ['# Drawing metadata request: Windows worker and five-field extraction', '',
    'The exact reported question now completes for the three selected PDFs through an isolated chat running the Windows Selector event loop. The response is built from native PDF title-block evidence, with no answering-model call. This fixes the reproduced application failure; it does not establish independent engineering acceptance.', '',
    '## Reproduction and root causes', '',
    '- Ollama responded to both model discovery and a bounded llama3.2:3b generation check. The reported error also reproduced without any answering-model call.',
    '- Windows Selector loops cannot run `asyncio.create_subprocess_exec`. Native drawing analysis raised `NotImplementedError`, which the generic chat error handler rendered as “The reply failed. Check Ollama, then retry this response.” The exact message was reproduced with all three PDFs in isolated fixtures.',
    '- PROJECT NO was missing as a distinct native field and was interpreted as project title. It now has its own requested field and ruled-column extraction.',
    '- Explicit “all these PDFs” now uses the selected PDF set rather than inheriting an earlier single-drawing scope. Label punctuation is excluded from project-name values.', '',
    '## Implementation and frozen boundaries', '',
    'Changed source files relative to the metadata-fix entry snapshot:', '']
lines += ['- `' + c['path'] + '`' for c in changes]
lines += ['',
    'The worker uses ordinary subprocess pipes and moves blocking communication to a thread. The OS resource boundary is installed before input is sent. Cancellation kills the child and drains its pipes before releasing the single worker slot, including repeated cancellation. Startup failures also kill/reap the child. Existing 30-second wall, 25-second CPU, 512 MiB memory, one-process, 64 KiB request and 8 MiB result limits remain unchanged.', '',
    'Native analysis is versioned as drawing-native-v4 so older cached analyses cannot silently omit project numbers. Existing evidence remains source/revision bound. Missing or conflicting fields stay unresolved; project numbers are not inferred from filenames or nearby drawing references.', '',
    f"The live database contains {final['live_files']} uploaded files at read-only inspection and remains SQLite PRE_ACTIVATION. Its bytes changed during verification: the application completed a retry of this request (message {live['message_id']}) and stored three ready native-v4 analyses. The read-only observation confirms all five values for each PDF and zero answering-model calls. This workflow did not create/retry that live message; tests used isolated databases. No storage migration or deployment change was made. llama3.2:3b, the embedding model, review mode and all frozen operating limits are unchanged.", '',
    'The regression wrapper correctly recorded database_unchanged=false. That guard and the first failed closeout attempt are retained; the passing focused/full child tests do not erase it. Byte-for-byte live-database stability across this run is Not Met due to application activity. Final reconciliation separately verifies unchanged source/configuration and PRE_ACTIVATION state; no live data was restored or overwritten to obtain a passing hash.', '',
    '## Actual verification', '', '| Run | Passed | Failed | Errors | Skipped |', '|---|---:|---:|---:|---:|',
    '| Before: three reproductions | 0 | 2 | 1 | 0 |',
    '| Expanded targeted checks | 10 | 0 | 0 | 0 |',
    f"| Final focused | {focused['tests']} | 0 | 0 | 0 |",
    f"| Final full regression | {full['tests']} | 0 | 0 | 0 |",
    '| Browser suites | 6 | 0 | 0 | 0 |', '',
    'Counts overlap; they are not additive unique tests. The final suites include the final project-label punctuation change. Tests cover the exact three-PDF request on a Selector loop, per-file source evidence, saved/released equality, separate project numbers, missing/conflicting fields, explicit all-file scope, mixed metadata/dimension requests, repeated cancellation, timeout, failed OS limits, and oversized worker input.', '',
    f"Final focused duration: {focused['seconds']} seconds. Final full duration: {full['seconds']} seconds. The isolated exact-request probe took {probe['seconds']} seconds after ingestion, with zero answering-model calls. This single development observation is not a p95 or a speedup claim; uploads used fixture embeddings and real native PDF analysis.", '',
    'The initial native-worker inspection encountered the sandbox’s Windows pipe PermissionError; permission-enabled runs used isolated test directories. That environment failure is distinct from the reproduced Selector-loop NotImplementedError. Existing test expectations and thresholds were not weakened.', '',
    'Commands (from Stage 9; use fresh result paths for another run):', '', '```powershell',
    "& '..\\.venv\\Scripts\\python.exe' -B tests/run_regression.py --pattern check_drawing_metadata.py --output tests/results/drawing-metadata-after-v2.json",
    "& '..\\.venv\\Scripts\\python.exe' -B tests/verify_completion.py --phase regression --output-dir tests/results/drawing-metadata-final-regression",
    "& '..\\.venv\\Scripts\\python.exe' -B tests/verify_completion.py --phase browser --output-dir tests/results/drawing-metadata-final-browser",
    "& '..\\.venv\\Scripts\\python.exe' -B tests/results/drawing-metadata-probe.py", '```', '',
    '## Captured corrected response', '', '```text', probe['answer'], '```', '',
    '## Separate acceptance status', '', '| Workstream | Status |', '|---|---|',
    '| Exact five-field, three-PDF request | Passed on the selected development PDFs |',
    '| Worker compatibility and safety checks | Passed |',
    '| Final engineering regression and browsers | Passed |',
    '| Live database hash stability across verification | Not Met: successful application retry recorded; warning retained |',
    '| Deployment, model limits and storage activation | Unchanged |',
    '| Existing general answer-quality and teaching qualification | Not Qualified; earlier unresolved cases remain |',
    '| Experimental planner promotion | Not Qualified; production routing retained |',
    '| Offline review tooling | Engineering regression passed; no new human submissions |',
    '| Independent general human acceptance | Pending |',
    '| Independent real P&ID acceptance | Pending |',
    '| Release-owner approval | Pending |', '',
    'Remaining limitations: this request inspects the first PDF page by default and reports that page explicitly; an explicit page request is supported. Unreadable/raster-only or unstructured title blocks remain unresolved. This task does not fix the previously reported humidity-comparison false refusal, two abstention proxy misses, or establish broad summary/teaching quality. Their earlier measurements remain historical evidence, not a fresh general-quality run on this snapshot.', '',
    'See [the earlier quality report](STAGE9_FOLLOWUP_RECOVERY_REPORT.md) for those outstanding limitations. No reviewer identities, human scores, real ground truth or release approval were fabricated.', '',
    'Evidence: [before](tests/results/drawing-metadata-before.json), [exact isolated response](tests/results/drawing-metadata-response.json), [successful live retry observation](tests/results/drawing-metadata-live-observation.json), [candidate](tests/results/drawing-metadata-candidate.json), [final manifest](tests/results/drawing-metadata-final-manifest.json), and [validation/change hashes](tests/results/drawing-metadata-validation.json).']
(stage / 'STAGE9_DRAWING_METADATA_FIX.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
handoff = stage / 'STAGE9_HANDOFF.md'
text = handoff.read_text(encoding='utf-8')
start = text.index('## Current continuation')
prefix = text[:text.index('## Active drawing-metadata fix')] if '## Active drawing-metadata fix' in text else text[:start]
block = f'''## Current drawing-metadata fix (supersedes the earlier checkpoints)

The reported five-field question now completes for page_13.pdf, page_14.pdf and
page_15.pdf on the Windows Selector event loop. The native worker no longer
raises the subprocess NotImplementedError misleadingly reported as an Ollama
failure. PROJECT NO is extracted separately; explicit all-PDF scope is preserved.

Final verification: **{focused['tests']} focused tests, {full['tests']} full regression
tests, and six browser suites passed**, with zero failures/errors/skips. All
{len(final['source_hashes'])} source hashes match the final candidate. No verification job is left pending.
The live database contains {final['live_files']} user-uploaded files. Its hash changed during
verification because the application recorded a successful retry of this exact
question. The failed database-stability guard is retained; tests themselves used
isolated databases, and this workflow made no live database writes. Historical
zero-file statements below belong to earlier snapshots.
Models, deployment and frozen limits are unchanged; migration remains inactive.

Read [STAGE9_DRAWING_METADATA_FIX.md](STAGE9_DRAWING_METADATA_FIX.md) for the exact
four-file scope, failed reproduction, full corrected answer, commands and limits.
General answer quality, teaching and planner promotion remain Not Qualified.
Both independent human acceptance tracks and release-owner approval remain Pending.
The earlier quality metrics below have not been remeasured by this targeted fix.

'''
handoff.write_text(prefix + block + text[start:].replace('## Current continuation', '## Earlier quality4 continuation', 1), encoding='utf-8')
status = stage / 'IMPLEMENTATION_STATUS.md'
text = status.read_text(encoding='utf-8')
start = text.index('## Current completion verification')
prefix = text[:text.index('## Active drawing-metadata fix')] if '## Active drawing-metadata fix' in text else text[:start]
status.write_text(prefix + block + text[start:].replace('## Current completion verification', '## Earlier quality4 verification', 1), encoding='utf-8')
print('Published metadata fix report:', len(checks), 'consistency checks; source changes:', [c['path'] for c in changes])
