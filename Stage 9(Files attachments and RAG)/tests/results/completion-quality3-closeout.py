"""Reconcile completed quality3 evidence without changing runtime or live data."""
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

candidate = read('completion-quality3-candidate-manifest.json')
entry = read('completion-quality3-entry-manifest.json')
phases = {}
checks = {}
for phase in ('regression', 'browser', 'live', 'drawing-retry', 'performance', 'qa-performance'):
    d = read(f'completion-quality3-verified-{phase}/commands.json')
    phases[phase] = d
    checks[phase+'_complete'] = d.get('complete', False) and all(c['exit_code']==0 for c in d['commands'])
    checks[phase+'_unchanged'] = d.get('sources_unchanged', False) and d.get('database_unchanged', False)
    checks[phase+'_snapshot'] = d['source_hashes']==candidate['source_hashes']
for name in ('focused', 'full'):
    d = read(f'completion-quality3-verified-regression/{name}.json')
    checks[name+'_passed'] = d['successful'] and not d['failures'] and not d['errors']
    checks[name+'_snapshot'] = d['sources_unchanged'] and d['source_hashes']==candidate['source_hashes']
assert all(checks.values()), checks
after = manifest()
for key in ('source_hashes', 'database_sha256', 'models', 'settings', 'effective_frozen_settings', 'dependencies'):
    checks[key] = after[key]==candidate[key]
for key in ('database_sha256', 'models', 'settings', 'effective_frozen_settings', 'dependencies'):
    checks['entry_'+key] = after[key]==entry[key]
before = read('completion-quality3-live-before.json')
live = read('completion-quality3-verified-live/retrieval-historical.json')
checks['released_equals_persisted'] = all(c['released_equals_persisted'] and not c['errors'] for c in live['cases'])
for side in ('baseline', 'candidate'):
    d=read(f'completion-quality3-verified-qa-performance/{side}.json')
    checks[side+'_qa'] = d['complete'] and d['sources_unchanged'] and all(c['released_equals_persisted'] and not c['errors'] for c in d['rows'])
assert all(checks.values()), checks
with (results/'completion-quality3-final-manifest.json').open('x', encoding='utf-8') as f:
    json.dump(after, f, indent=2)
misses=[{'id':c['id'], 'metrics':{k:c[k] for k in ('hit_at_k','answer_fact_terms','abstention_correct') if c.get(k) is not None and c[k]<1}}
        for c in live['cases'] if any(c.get(k) is not None and c[k]<1 for k in ('hit_at_k','answer_fact_terms','abstention_correct'))]
artifacts=[p for phase in phases for p in (results/f'completion-quality3-verified-{phase}').glob('*.json') if '.progress.' not in p.name]
report={'created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'checks':checks,
        'all_closeout_checks_passed':all(checks.values()), 'remaining_metric_misses':misses,
        'before':before['overall'], 'after':live['overall'], 'human_acceptance':after['human_acceptance'],
        'artifact_sha256':{str(p.relative_to(stage)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts},
        'qualification':'Engineering checks passed; automated general quality and planner remain Not Qualified; human gates Pending.'}
with (results/'completion-quality3-final-validation.json').open('x', encoding='utf-8') as f:
    json.dump(report, f, indent=2)
print('Closeout:',len(checks),'checks passed; remaining metric misses:',misses)

focused=read('completion-quality3-verified-regression/focused.json')
full=read('completion-quality3-verified-regression/full.json')
planner=read('completion-quality3-verified-live/planner.json')['summary']
changes=read('completion-quality3-source-changes.json')['source_changes']
lines=['# Stage 9 quality continuation: ambiguity and source attribution', '',
    'Final results reconciled on '+datetime.date.today().isoformat()+'. This report supersedes the preceding quality2 checkpoint for the current snapshot. Stage 9 is not fully accepted.', '',
    '## Reproductions and implemented changes', '',
    '- Fresh exposed baseline: 40 live cases. Four of 19 focused checks failed before the initial changes; a subsequent quoted-answer reproduction failed in a 22-test run before its correction. Raw failures are preserved.',
    '- Generic source attribution was mistaken for an unsupported factual change. A bounded normalizer removes only recognized framing and retains the original text in the claim ledger. The resulting statement still passes ordinary identifier, value, condition and citation checks. A quoted statement must match a complete authoritative source statement; a clipped condition or forged citation remains rejected.',
    '- Ambiguous assignment questions could select an arbitrary entity from retrieved text. The application now asks for an identifier without generation when the immediate completed ancestor user request has no unique identifier. A unique antecedent on the current branch may be reused after existing file/revision checks. This is a deliberately narrow assignment-reference grammar, not a general pronoun resolver.',
    '- Complete-context and answer-reference paths omitted source diagnostics used by the exposed retrieval metric. They now record the actual supplied canonical sources. The grader and thresholds are unchanged; this part of a higher retrieval score is accounting correction, not new retrieval capability.',
    '- Answer instructions retain the requested attribute rather than demanding unasked appearance, acquisition or cost details. The prompt alone did not fix the token refusal. Recognizing a complete literal source quotation within a bounded attribution frame preserved the supported token statement.', '',
    '## Exact scope and frozen state', '',
    'Changed hashed source files relative to the actual isolated pre-edit copy:', '']
lines += ['- `'+c['path'].replace('\\','/')+'`' for c in changes]
lines += ['', 'Before/after hashes: [change manifest](tests/results/completion-quality3-source-changes.json). All 158 final source hashes match the tested candidate. Database, model digests, settings and dependencies match entry. The actual database remains SQLite PRE_ACTIVATION; storage migration and deployment are unchanged.',
    '', 'Reasoning remains `llama3.2:3b`, embeddings `embeddinggemma:latest`, semantic review off, retrieval rounds 2, planner decisions 4, tools 8, bounded repairs 1, context 16,384 and text-model concurrency 1.', '',
    '## Verification', '', '| Run | Passed | Failed | Errors | Skipped |', '|---|---:|---:|---:|---:|',
    '| Initial focused reproduction | 15 | 4 | 0 | 0 |',
    '| Quoted-answer reproduction before correction | 21 | 1 | 0 | 0 |',
    '| Final preflight | 50 | 0 | 0 | 0 |',
    f"| Final focused | {focused['tests']-focused['failures']-focused['errors']-len(focused['skipped'])} | {focused['failures']} | {focused['errors']} | {len(focused['skipped'])} |",
    f"| Full regression | {full['tests']-full['failures']-full['errors']-len(full['skipped'])} | {full['failures']} | {full['errors']} | {len(full['skipped'])} |",
    '| Browser suites | 6 | 0 | 0 | 0 |', '',
    f"Focused elapsed: {focused['seconds']} s; full elapsed: {full['seconds']} s. Counts overlap and must not be summed. All seven live commands completed; this does not imply every quality threshold passed.", '',
    'The initial sandbox browser attempt failed all six suites because Windows denied access to temporary test directories. The initial sandbox regression was interrupted and is not a completed pass. The definitive regression/browser fixtures used the required permission. The first live drawing measurement scored 1/7: six requests safely reported native analysis unavailable with PermissionError. Its affected drawing check was rerun with the required permission, under `completion-quality3-verified-drawing-retry`; both measurements are retained. Two early PowerShell-redirected probes reported shell failure on a dependency warning despite completed result JSON; final verification uses subprocess exit codes and retained logs.', '',
    '## Exposed quality measurements', '', '| Metric | Fresh before | Final after |', '|---|---|---|']
for key in ('hit_at_k','recall_at_k','mrr','ndcg','route_correct','tool_correct','answer_fact_terms','citation_validity','abstention_correct'):
    values=[]
    for d in (before,live):
        m=d['overall'][key];values.append(f"{m['mean']:.4f} on {m['measured_cases']} cases" if m['mean'] is not None else 'Unmeasured')
    lines.append('| '+key+' | '+' | '.join(values)+' |')
lines += ['', 'These are already exposed synthetic cohorts, including files named held_out. Term presence, source resolution and phrase-based abstention are proxies, not independent entailment or human scores. Fresh baseline variation from quality2 is retained rather than selecting the more favorable old result.', '',
    'Remaining unmet proxy metrics:']
lines += ['- `'+c['id']+'`: '+', '.join(c['metrics'])+'.' for c in misses] or ['- None in this exposed cohort; independent qualification still unavailable.']
lines += ['', 'Planner measurements (unchanged gates; neither mode promoted):']
for mode,d in planner.items():
    lines.append(f"- {mode}: validity {d['valid_rate']}, scope accuracy {d['selection_scope_accuracy']}; meets thresholds: {d['meets_first_decision_thresholds']}.")
for name in ('table-development','table-historical-regression','book','drawings'):
    folder='drawing-retry' if name=='drawings' else 'live'
    d=read(f'completion-quality3-verified-{folder}/{name}.json');lines.append(f"- {name}: {d['passed']}/{d['total']} limited development/regression checks passed.")
lines += ['', '## Actual answer examples', '']
for cid in ('long_chronicle-2','cargo_registry-4','poisoned_catalog-2','cargo_registry-2'):
    lines.append('`'+cid+'`:')
    for label,d in (('Before',before),('After',live)):
        c=next(c for c in d['cases'] if c['id']==cid)
        lines += ['',label+':', '', '```text', c['answer'], '```']
    lines.append('')
lines += ['## Matched performance', '',
    'Benchmarks ran serially after regression/browser/live jobs completed. The baseline is an actual pre-edit copy verified against all 158 entry hashes, not reconstructed or a historical HEAD substitution. Real fixture ingestion is outside the request timer. Cold unloads the answering model; warm verifies residency. OS caches are uncontrolled.', '',
    '| Probe | Cache | Before seconds | After seconds |', '|---|---|---:|---:|']
for folder,cache_key in (('performance','cache_condition'),('qa-performance','cache')):
    a=read(f'completion-quality3-verified-{folder}/baseline.json')['rows']
    b=read(f'completion-quality3-verified-{folder}/candidate.json')['rows']
    for x,y in zip(a,b):
        assert (x['case'],x[cache_key])==(y['case'],y[cache_key])
        lines.append(f"| {x['case']} | {x[cache_key]} | {x['seconds']} | {y['seconds']} |")
lines += ['', 'All sixteen observations completed; inspect the raw answers alongside latency. Two cases per cache state do not support p95 or a general speedup claim. Raw traces record first validated server output, verification/retrieval timing, model calls, available tokens, process lifetime memory and residency. Server output is not browser acknowledgment; process lifetime peak includes setup; Ollama residency is not peak GPU allocation.', '',
    '## Separate acceptance decisions and limitations', '',
    '| Workstream | Status | Boundary |', '|---|---|---|',
    '| Engineering regressions and browser behavior | Passed | Frozen final snapshot; isolated fixtures |',
    '| Baseline and frozen limits | Passed | Matched source/configuration/model/database evidence |',
    '| Source attribution and guarded release | Passed within tested scope | Complete statements still require factual/provenance checks |',
    '| Ambiguous assignment references | Passed within tested scope | Immediate unique user identifier or clarification; narrow grammar |',
    '| Routing/tables | Passed on exposed checks | No independent qualification inferred |',
    '| Native P&ID development | Passed on limited development checks | Real-sheet metrics unavailable |',
    '| Full-document synthesis/teaching | Not Qualified | General completeness, audience and analogy quality remain unestablished |',
    '| General automated answer quality | Not Qualified | Remaining failures, proxy limits and no fresh independent holdout |',
    '| Experimental planner promotion | Not Qualified | Existing production routing retained |',
    '| Offline review infrastructure | Passed on synthetic engineering checks | Genuine enrollment/reviews still external |',
    '| Matched performance | Completed measurement | No general speedup or p95 claim |',
    '| General human acceptance | Pending | No genuine eligible independent assessments |',
    '| Real P&ID human acceptance | Pending | No qualified independent real-sheet truth/sign-offs |',
    '| Release-owner approval | Pending | No genuine approval |',
    '| Remote review | Not Implemented | Required workflow remains offline |', '',
    'Redundant limitation sentences can remain after a supported answer, including the targeted token preflight. Some supported paraphrases remain rejected with semantic review off. Explicit negative source statements can fail the unchanged abstention wording proxy; do not alter the grader or rewrite correct answers merely to match its phrases. Broader ambiguity, synthesis/teaching and real-drawing capabilities remain unqualified. Prior legacy Exact-label compatibility and privilege-dependent file-symlink-probe caveats remain documented in the earlier report.', '',
    'Evidence: [final manifest](tests/results/completion-quality3-final-manifest.json), [validation](tests/results/completion-quality3-final-validation.json), and `tests/results/completion-quality3-verified-*/commands.json` for exact commands and exits. Earlier reports and all failed diagnostic attempts are retained. Review custody and genuine-human next steps remain in [review/README.md](review/README.md).']
(stage/'STAGE9_QUALITY_CONTINUATION_REPORT.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
