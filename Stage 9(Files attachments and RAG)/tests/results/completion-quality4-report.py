"""Write the current handoff only from completed, snapshot-bound measurements."""
import json
from pathlib import Path

stage=Path(__file__).resolve().parents[2]
results=stage/'tests/results'
def read(name):
    return json.loads((results/name).read_text(encoding='utf-8'))

validation=read('completion-quality4-final-validation.json')
assert validation['all_closeout_checks_passed']
focused=read('completion-quality4-final-regression/focused.json')
full=read('completion-quality4-final-regression/full.json')
assert not focused['skipped'] and not full['skipped'], 'Report skipped checks explicitly before publication'
original=read('completion-quality3-live-before.json')
previous=read('completion-quality3-verified-live/retrieval-historical.json')
current=read('completion-quality4-final-live/retrieval-historical.json')
changes=read('completion-quality4-final-source-changes.json')
planner=read('completion-quality4-final-live/planner.json')['summary']
for name in ('table-development','table-historical-regression','book','drawings'):
    measurement=read(f'completion-quality4-final-live/{name}.json')
    assert measurement['passed']==measurement['total'], 'Record the failed limited workstream before publication: '+name
lines=['# Stage 9 final continuation: supported answers and scoped follow-ups', '',
    'This is the current measured checkpoint. The source changes are implemented in the application. Engineering verification passed on the frozen final snapshot. General automated quality and experimental planner promotion remain Not Qualified; both independent human tracks and release-owner approval remain Pending.', '',
    '## Implemented changes and reproduced failures', '',
    '| Defect / severity | Root cause and correction | Focused evidence |', '|---|---|---|',
    '| Ambiguous assignment chose a neighboring entity / high | An ownership pronoun could inherit arbitrary retrieved content. Resolve only a unique identifier in the immediate ancestor user request after selected-file/revision checks; otherwise request clarification without generation. | Three assignment chat tests, including a positive uniquely scoped follow-up and rejection of an older unrelated entity |',
    '| Correct source statements acquired false limitations / medium | Generic attribution was treated as a changed claim. Remove only bounded source framing, then apply the unchanged factual/provenance checks; preserve original wording in the ledger. Named-source, causal and arbitrary suffixes are not stripped. | Positive source-framing cases; changed identifiers, clipped conditions and forged-citation controls |',
    '| Correct required token was refused / medium | The model demanded unasked details and its correct literal quotation was rejected with its surrounding attribution. Revised instructions retain requested scope; a complete literal source quotation inside a recognized frame now reaches normal validation. The prompt change alone was insufficient. | Failed quoted-answer reproduction, passing final regression, real token probes |',
    '| Security-clause follow-up refused / medium | A draft refusal about an unasked return clause disabled recovery of the requested security clause. A narrow What/How-about grammar now requires an exact source subject and recovers the complete copular/requirement sentence, including conditions and negation. | Two reproduced failures; guard against substituting another clause; final full suite and live comparison |',
    '| Complete-context retrieval metric missed supplied evidence / low | Early context/reference return paths omitted source diagnostics. Record actual supplied sources without changing the grader or thresholds. | Source diagnostics equal the canonical supplied bundle in an integration test |', '',
    'Implementation owner: coding agent; this is not a human acceptance reviewer identity.', '',
    'The attribution and ambiguity iteration first passed 200 focused / 385 full tests. Its live run exposed the scoped-follow-up defect; the subsequent correction received a new complete verification run. The first quality4 verification was interrupted after an unrelated return-clause fill sentence exposed one more selection defect; exact available subjects now take priority over generic word overlap. Its additional failing reproduction is retained. Only the completion-quality4-final-* results apply to the final source. The earlier results remain in [the intermediate continuation report](STAGE9_QUALITY_CONTINUATION_REPORT.md).', '',
    '## Exact files and frozen boundaries', '',
    'Six hashed source files changed across this continuation (relative to quality3 entry):', '']
lines += ['- `'+c['path'].replace('\\','/')+'`' for c in changes['combined_continuation_changes']]
lines += ['', 'The final follow-up increment changes only `RAG/evidence_contract.py` and `tests/check_completion_relevance.py`. [The change manifest](tests/results/completion-quality4-final-source-changes.json) records both scopes and every before/after hash.', '',
    'Additional deliverables are this report, the intermediate report, updated `STAGE9_HANDOFF.md` / `IMPLEMENTATION_STATUS.md`, and diagnostic/result/benchmark scripts under `tests/results/completion-quality3-*` and `completion-quality4-*`. Earlier documents, failures and snapshots remain available.', '',
    'All 158 current source hashes match the final candidate. The actual SQLite database remains PRE_ACTIVATION with zero live files at read-only inspection; database bytes, deployment settings, models and dependencies remain unchanged. No vector migration was activated.', '',
    'Frozen configuration remains llama3.2:3b, embeddinggemma:latest, semantic claim review off, two retrieval rounds, four planner decisions, eight tools, one bounded repair, 16,384 context tokens and text-model concurrency one. No grader or automated acceptance threshold was relaxed.', '',
    '## Test counts and commands', '', '| Run | Passed | Failed | Errors | Skipped |', '|---|---:|---:|---:|---:|',
    '| Initial attribution/ambiguity reproduction | 15 | 4 | 0 | 0 |',
    '| Quoted-answer reproduction before correction | 21 | 1 | 0 | 0 |',
    '| Scoped-follow-up reproduction before correction | 23 | 2 | 0 | 0 |',
    '| Exact-subject priority reproduction before correction | 0 | 1 | 0 | 0 |',
    f"| Final focused | {focused['tests']-focused['failures']-focused['errors']-len(focused['skipped'])} | {focused['failures']} | {focused['errors']} | {len(focused['skipped'])} |",
    f"| Final full regression | {full['tests']-full['failures']-full['errors']-len(full['skipped'])} | {full['failures']} | {full['errors']} | {len(full['skipped'])} |",
    '| Final browser suites | 6 | 0 | 0 | 0 |', '',
    f"Focused duration: {focused['seconds']} s. Full duration: {full['seconds']} s. The full suite includes 14 new tests relative to the original 375-test handoff. Focused/full and historical counts overlap; do not sum them as unique tests.", '',
    'Final commands, run from Stage 9 (use new result paths for future runs):', '', '```powershell',
    "& '..\\.venv\\Scripts\\python.exe' -B tests/verify_completion.py --phase regression --output-dir tests/results/completion-quality4-final-regression",
    "& '..\\.venv\\Scripts\\python.exe' -B tests/verify_completion.py --phase browser --output-dir tests/results/completion-quality4-final-browser",
    "& '..\\.venv\\Scripts\\python.exe' -B tests/verify_completion.py --phase live --output-dir tests/results/completion-quality4-final-live",
    "& '..\\.venv\\Scripts\\python.exe' -B tests/results/completion-quality4-finish-benchmarks.py",
    '```', '',
    'The regression harness runs focused checks before the full suite. Final regression, browser and live commands used the permission needed for isolated Windows temporary directories. Initial quality3 sandbox browser failures and a 1/7 drawing run were PermissionError cases, retained separately; the permission-enabled drawing retry passed 7/7. The initial sandbox regression was interrupted, not counted as a pass. Early PowerShell redirection also surfaced dependency warnings as shell errors despite completed JSON; definitive command records use child process exit codes. The earlier closeout guard rejected a changed development-test hash; the exact tested hash was restored before closing that snapshot, and the new tests then received a separate baseline/candidate/final run.', '',
    '## Exposed quality results', '',
    '| Metric | Fresh original baseline | Intermediate quality3 | Final quality4 |', '|---|---|---|---|']
for key in ('hit_at_k','recall_at_k','mrr','ndcg','route_correct','tool_correct','answer_fact_terms','citation_validity','abstention_correct'):
    values=[]
    for report in (original,previous,current):
        m=report['overall'][key]
        values.append(f"{m['mean']:.4f} / {m['measured_cases']} measured" if m['mean'] is not None else 'Unmeasured')
    lines.append('| '+key+' | '+' | '.join(values)+' |')
lines += ['', 'All three runs use the exposed 40-case cohort. These are development/regression proxies, not independently curated qualification or human scores. The retrieval improvement partly corrects missing source diagnostics. Citation denominators can change. Variability between repeated runs on the same earlier source is retained; historical results are not substituted for the fresh baseline.', '',
    'Other final live results:', '']
for name in ('table-development','table-historical-regression','book','drawings'):
    d=read(f'completion-quality4-final-live/{name}.json')
    lines.append(f"- {name}: {d['passed']}/{d['total']} on the existing limited checks.")
for mode,d in planner.items():
    lines.append(f"- Planner {mode}: validity {d['valid_rate']}, selection/scope {d['selection_scope_accuracy']}, meets existing first-decision gates: {d['meets_first_decision_thresholds']}.")
lines += ['', 'All seven live commands completed. A zero command exit is measurement completion, not automatic quality qualification.', '', '## Answer examples', '']
for cid in ('cargo_registry-4','long_chronicle-2','museum_agreements-2','museum_agreements-4','poisoned_catalog-2','cargo_registry-2'):
    lines.append('`'+cid+'`:')
    baseline=previous if cid in ('museum_agreements-2','museum_agreements-4') else original
    for label,report in (('Before (intermediate snapshot)' if baseline is previous else 'Before (fresh original baseline)',baseline),('After',current)):
        case=next(c for c in report['cases'] if c['id']==cid)
        lines += ['',label+':', '', '```text',case['answer'],'```']
    lines.append('')
lines += ['## Matched performance', '',
    'The immediate predecessor is an actual isolated pre-edit quality3 source copy with 158 matching hashes. Summary and QA benchmarks ran serially after all final verification workloads. The follow-up QA benchmark establishes its prior comparison outside the timed request, records that setup, then explicitly unloads or verifies answering-model residency for cold/warm conditions. Ingestion and residency setup are also untimed. No other inference job was launched concurrently by this workflow.', '',
    '| Probe | Cache | Before seconds | After seconds |', '|---|---|---:|---:|']
for folder,cache in (('performance','cache_condition'),('qa-performance','cache')):
    old=read(f'completion-quality4-final-{folder}/baseline.json')['rows']
    new=read(f'completion-quality4-final-{folder}/candidate.json')['rows']
    for a,b in zip(old,new):
        assert (a['case'],a[cache])==(b['case'],b[cache])
        lines.append(f"| {a['case']} | {a[cache]} | {a['seconds']} | {b['seconds']} |")
lines += ['', 'Sixteen observations cover two summary and two QA cases, each baseline/candidate and cold/warm. Inspect answers with timings: model variation can make a particular before probe better than its earlier cohort result. Two cases per cache state do not support p95 or a general speedup claim. OS caches are uncontrolled; first release is a validated server delta, not browser acknowledgment. Python process lifetime peak includes setup; Ollama resident allocation is not GPU peak. Raw traces retain retrieval/verification timing, calls, available tokens, errors, answers and memory observations.', '',
    '## Remaining failures and separate acceptance', '', 'Unmet frozen proxy metrics in the final exposed cohort:', '']
misses=validation['remaining_metric_misses']
lines += ['- `'+c['id']+'`: '+', '.join(c['metrics'])+'.' for c in misses] or ['- None in this cohort; this does not establish independent qualification.']
lines += ['', 'The humidity comparison (museum_agreements-4) remains an unresolved false refusal: the final run retrieved no relevant evidence, whereas the intermediate run supplied both policies. The original fresh baseline also missed it. This is an observed loss relative to the intermediate measurement; the available runs do not isolate its cause or establish a stable regression rate. The final answer and all three measurements are retained, and general comparison quality remains Not Qualified.', '',
    'The explicit negative source statements in poisoned_catalog-2 and cargo_registry-2 can fail the fixed abstention wording proxy despite being source-supported. Their scores remain unchanged; no grader relaxation or artificial wording fix is used. Redundant limitations, supported paraphrase rejection, general pronoun resolution, and completeness/audience/analogy quality remain bounded or unqualified with semantic review off. The new exact-subject recovery is deliberately narrow; it does not prove general semantic understanding.', '',
    '| Workstream | Status | Remaining boundary |', '|---|---|---|',
    '| Engineering regression/browser verification | Passed | Final unchanged source; rerun after future edits |',
    '| Baseline and frozen operational constraints | Passed | Live database/deployment/migration unchanged |',
    '| Source framing, guarded release, ambiguity and follow-up fixes | Passed within tested scope | Narrow grammars; general semantic assurance unavailable |',
    '| Routing and exact tables | Passed on exposed checks | Fresh independent qualification unavailable |',
    '| Native P&ID development | Passed on limited development checks | No real-corpus detection/topology qualification claimed |',
    '| Full-document synthesis and teaching | Not Qualified | General usefulness and completeness unestablished |',
    '| General automated answer-quality qualification | Not Qualified | Proxy failures/limits and no fresh independent holdout |',
    '| Experimental planner promotion | Not Qualified | Production routing retained |',
    '| Offline review infrastructure | Passed on synthetic engineering checks | Genuine enrollment and assessments still external |',
    '| Matched performance measurement | Completed | Small sample; no p95/general speedup claim |',
    '| General independent human acceptance | Pending | Qualified independent reviewers and assessments needed |',
    '| Real P&ID independent human acceptance | Pending | Independent original-sheet truth and expert sign-offs needed |',
    '| Release-owner approval | Pending | Genuine owner decision after gates pass |',
    '| Remote review | Not Implemented | Offline workflow retained |', '',
    'No reviewer identities, scores, real ground truth or approvals were fabricated. Prior legacy Exact-label compatibility and the separate privilege-dependent file-symlink-probe caveat remain in the historical reports. Follow [review/README.md](review/README.md) for genuine enrollment, encrypted assignments, independent annotation/scoring, adjudication and owner approval.', '',
    'Evidence: [candidate](tests/results/completion-quality4-final-candidate-manifest.json), [final manifest](tests/results/completion-quality4-final-manifest.json), [validation](tests/results/completion-quality4-final-validation.json), [source changes](tests/results/completion-quality4-final-source-changes.json), and `tests/results/completion-quality4-final-*/commands.json` for exact commands and exits.']
(stage/'STAGE9_FOLLOWUP_RECOVERY_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
handoff=stage/'STAGE9_HANDOFF.md'
text=handoff.read_text(encoding='utf-8')
marker = ('## Active continuation (supersedes the historical checkpoint below)'
          if '## Active continuation (supersedes the historical checkpoint below)' in text
          else '## Current continuation (supersedes the historical checkpoint below)')
start=text.index(marker)
end=text.index('## Historical quality2 checkpoint',start)
block=f'''## Current continuation (supersedes the historical checkpoint below)

The current source passes **{focused['tests']} focused tests, {full['tests']} full
regression tests and all six browser suites**, with {full['failures']} full-suite
failures, {full['errors']} errors and {len(full['skipped'])} skips. All final verification and
matched benchmark jobs have completed. All 158 source hashes match the tested
candidate. Database, deployment, models, frozen limits and dependencies are unchanged.

Reconciled on 2026-10-25 (Asia/Calcutta). In the exposed 40-case quality cohort,
answer-term checks pass 29/30, citation checks 23/23, and abstention checks 8/10.
Three cases still miss at least one quality metric: the humidity comparison
(`museum_agreements-4`) and two abstention wording checks (`poisoned_catalog-2`,
`cargo_registry-2`). These remain recorded failures despite the passing
engineering suite. General quality is not qualified by the regression count.

Read [STAGE9_FOLLOWUP_RECOVERY_REPORT.md](STAGE9_FOLLOWUP_RECOVERY_REPORT.md) for
the exact six-file continuation scope, root causes, before/after measurements,
all retained failed attempts and remaining proxy failures. The final increment
changes only `RAG/evidence_contract.py` and `tests/check_completion_relevance.py`.
It follows the completed 200-focused/385-full intermediate snapshot recorded in
[STAGE9_QUALITY_CONTINUATION_REPORT.md](STAGE9_QUALITY_CONTINUATION_REPORT.md).

The fixes preserve complete source statements through bounded attribution frames,
clarify ambiguous assignment references, recover exactly requested clause subjects
after an unrelated refusal, and record sources supplied by complete-context paths.
General quality, teaching and experimental planner promotion remain **Not Qualified**.
Both human tracks and release-owner approval remain **Pending**.

Definitive current evidence: `tests/results/completion-quality4-final-*`,
[final manifest](tests/results/completion-quality4-final-manifest.json),
[validation](tests/results/completion-quality4-final-validation.json), and
[change manifest](tests/results/completion-quality4-final-source-changes.json).
There are no queued tests left for this source. Future changes require a new
baseline/candidate and focused-then-full verification. Preserve the historical
results below; their counts apply only to their own snapshots. The reviewer
custody and frozen operating instructions below still apply.

'''
handoff.write_text(text[:start]+block+text[end:],encoding='utf-8')
status=stage/'IMPLEMENTATION_STATUS.md'
text=status.read_text(encoding='utf-8')
end=text.index('## Historical checkpoints')
status.write_text(f'''# Stage 9 implementation status

## Current completion verification

The final continuation passes **{focused['tests']} focused tests, {full['tests']} full
regression tests and six browser suites**, with zero regression failures/errors/skips.
All final jobs have completed against the unchanged 158-file snapshot.
See [the current report](STAGE9_FOLLOWUP_RECOVERY_REPORT.md) and
[handoff](STAGE9_HANDOFF.md) for exact changes, before/after measurements,
remaining failures and separate workstream decisions.

General automated quality, teaching and experimental planner promotion remain
**Not Qualified**. Both independent human acceptance tracks and owner approval
remain **Pending**. No identities, real-drawing truth, scores or approvals were fabricated.

The actual database remains SQLite PRE_ACTIVATION, with zero live files at
read-only inspection. Database bytes, deployment settings, models, dependencies
and frozen limits remain unchanged; no live migration was activated.

The authoritative specification remains
`Stage_9_Revised_Completion_and_Human_Acceptance_Plan.md`. Earlier reports retain
their snapshot-specific results: [initial completion](STAGE9_COMPLETION_REPORT.md),
[quality2](STAGE9_QUALITY_FOLLOWUP_REPORT.md), and
[quality3](STAGE9_QUALITY_CONTINUATION_REPORT.md).

'''+text[end:],encoding='utf-8')
print('Current report, handoff and implementation status updated from final measured evidence.')
