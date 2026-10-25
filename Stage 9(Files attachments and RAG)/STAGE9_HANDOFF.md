# Stage 9 handoff — 2026-10-24

## Current drawing-metadata fix (supersedes the earlier checkpoints)

The reported five-field question now completes for page_13.pdf, page_14.pdf and
page_15.pdf on the Windows Selector event loop. The native worker no longer
raises the subprocess NotImplementedError misleadingly reported as an Ollama
failure. PROJECT NO is extracted separately; explicit all-PDF scope is preserved.

Final verification: **214 focused tests, 399 full regression
tests, and six browser suites passed**, with zero failures/errors/skips. All
159 source hashes match the final candidate. No verification job is left pending.
The live database contains 3 user-uploaded files. Its hash changed during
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

## Earlier quality4 continuation (supersedes the historical checkpoint below)

The current source passes **204 focused tests, 389 full
regression tests and all six browser suites**, with 0 full-suite
failures, 0 errors and 0 skips. All final verification and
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

## Historical quality2 checkpoint

The implementation and final automated verification described below are complete
for the current source snapshot. **Stage 9 is not fully accepted.** General
answer-quality qualification, teaching quality and experimental planner promotion
remain Not Qualified. Both independent human tracks and release-owner approval
remain Pending. No reviewer identities, scores, real P&ID truth or approvals
have been fabricated. An overall completion percentage would hide these gates.

## Start here

- Authoritative specification: [Stage_9_Revised_Completion_and_Human_Acceptance_Plan.md](Stage_9_Revised_Completion_and_Human_Acceptance_Plan.md).
  Read it completely before further implementation.
- Current measured results and seven-file continuation scope:
  [STAGE9_QUALITY_FOLLOWUP_REPORT.md](STAGE9_QUALITY_FOLLOWUP_REPORT.md).
- Earlier implementation, root causes, 17-file continuation scope and offline
  review design: [STAGE9_COMPLETION_REPORT.md](STAGE9_COMPLETION_REPORT.md).
  Its 363-test results belong to the preceding snapshot; the current full count is 375.
- Offline review operation and custody: [review/README.md](review/README.md).
- Current evidence binding: [handoff manifest](tests/results/completion-quality2-handoff-manifest.json)
  and [handoff validation](tests/results/completion-quality2-handoff-validation.json).

Repository: `D:\Projects\LLM-chat-interface-tutorial`.
Application: `Stage 9(Files attachments and RAG)`.
Use the repository virtual environment, `..\.venv\Scripts\python.exe`, from the
application directory. Global Python previously lacked required dependencies.
At handoff, repository HEAD is `b19989c` (`10/21/2026`). Existing implementation
was already tracked with a clean working tree before this handoff's new manifest
and documentation edits. Do not assume the earlier implementation is an
uncommitted patch or reset it. This handoff does not create a commit.

## What is implemented

The prior implementation includes a versioned evidence contract, deterministic
claim/value/identifier checks, guarded final answer release and persistence,
selected-source and revision checks, exact table tools, bounded full-document
acquisition and cited synthesis, native drawing safeguards, and independent
review assurance fields. One local drawing review displays “Locally reviewed”
and leaves independent acceptance Pending.

The latest continuation reproduced and repaired two live failures: the feeding
schedule approver question now cites the curator instead of refusing despite
available evidence; the ridge-elevation question now states the missing evidence
instead of replacing the requested answer with a cable-car fact. It also limits
neighboring-identifier leakage in narrow questions, preserves supported partial
answers, and avoids a spurious missing-citation warning for a factual abstention.

Single-document QA can reuse bounded complete readable text after both retrieval
rounds fail, subject to a minimum topic/identifier connection and the existing
all-or-nothing context budget. It does not choose arbitrarily among selected
files, treat partial text as complete, or use image descriptions as literal text.
This is a bounded recovery mechanism, not a general semantic verifier.

Offline review infrastructure includes encrypted signed assignments/submissions,
independent reviewer enrollment checks, a standalone viewer/annotation UI,
strict scoped import, immutable originals, correction/withdrawal/revocation,
adjudication, drawing metrics, audit receipts and separate acceptance gates.
Synthetic tests establish engineering behavior only. Remote review is intentionally
Not Implemented.

Exact latest hashed source changes, relative to the entry manifest:

| File | Change |
|---|---|
| `RAG/evidence_contract.py` | Bounded unavailable-detail, subject and identifier relevance helpers |
| `RAG/claim_gate.py` | Narrow recovery, partial answer preservation and abstention accounting |
| `RAG/document_agent.py` | Budgeted single-document QA acquisition and truthful coverage metadata |
| `main.py` | Avoid inappropriate citation warning on a validated abstention |
| `tests/check_completion_relevance.py` | Twelve regression tests for reproduced failures and boundaries |
| `tests/evaluate_rag.py` | Record claim/acquisition details and released/persisted equality; graders unchanged |
| `tests/verify_completion.py` | Broader focused checks and explicit performance baseline selection |

Before/after hashes: [completion-quality2-source-changes.json](tests/results/completion-quality2-source-changes.json).
Earlier exact changes and the broader inherited implementation inventory are
linked in the previous completion report. The seven rows above are not a claim
that only seven files changed across the whole Stage 9 project.

This handoff changes only `STAGE9_HANDOFF.md`, `STAGE9_QUALITY_FOLLOWUP_REPORT.md`,
`IMPLEMENTATION_STATUS.md`, and adds the two handoff JSON artifacts linked above.
It does not change application code, the database or deployment settings.

## Completed verification and actual progress

### Debugging history behind the progress updates

The earlier progress messages describe intermediate checkpoints, not additional
unfinished work. Their final outcomes are:

- **Root causes reproduced live:** recovery could replace an unanswered draft
  with loosely related source sentences; lexical retrieval could discard a short
  document containing the answer to a paraphrased question.
- **Recovery corrected:** preserve narrow abstentions and supported portions,
  reject unrelated identifiers for narrow questions, and avoid a spurious citation
  error when saving an abstention. The ridge-elevation case no longer substitutes
  a cable-car fact.
- **Acquisition corrected:** reuse the existing bounded complete-context path
  after retrieval finds no evidence in an eligible single selected document.
  The live paraphrase case now answers: “The curator authorizes schedule changes.”
- **Boundaries checked:** oversized documents and multiple selected files do not
  use this recovery path; source isolation, saved-output equality and necessary
  related equipment references in summaries are covered by the expanded tests.
- **Intermediate fixture failure explained:** the first multi-file probe uploaded
  identical contents, which correctly deduplicated into one file. The fixture was
  changed to distinct documents and asserted distinct IDs. Production deduplication
  and the isolation assertion were not weakened. Its failed result is preserved.
- **Candidate frozen and baseline verified:** 158 candidate source hashes;
  database, models, settings and dependencies unchanged. The isolated immediate
  predecessor reconstruction matched all 157 entry hashes.
- **Final runs completed:** the “121 focused cases passed so far” update was an
  interim observation. The final focused result is 190 passed; the final full
  result is 375 passed. All six browser suites, both table cohorts, book, drawing,
  summary and planner measurements finished. Planner measurement completion does
  not mean planner qualification. Both matched performance benchmarks finished.

### Explicit pass/fail counts

| Recorded run | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|
| Initial nine reproduction tests, before fixes | 3 | 6 | 0 | 0 |
| First combined post-fix focused run | 31 | 0 | 0 | 0 |
| Intermediate expanded twelve-test run, including invalid multi-file fixture | 11 | 1 | 0 | 0 |
| Corrected twelve-test preflight | 12 | 0 | 0 | 0 |
| Final focused suite | 190 | 0 | 0 | 0 |
| Final full regression suite | 375 | 0 | 0 | 0 |

The intermediate reports are
[before](tests/results/completion-quality2-focused-before.json),
[first combined post-fix run](tests/results/completion-quality2-focused-after-v1.json),
[fixture failure](tests/results/completion-quality2-focused-after-v2.json), and
[corrected preflight](tests/results/completion-quality2-focused-after-v3.json).
Historical failures are not current regression failures. These runs overlap;
do not sum their counts into a unique-test total. Separately, the exposed quality
evaluation still has three failed abstention checks, one missing-answer-term
case and one retrieval-hit miss, detailed below. Those are quality metric failures,
not failures in the passing 375-test engineering suite.

All queued final jobs completed. No test run remains pending for this snapshot.
The current **158 hashed source files** match the tested candidate exactly.
The handoff validation records **26 passing consistency checks**, including
unchanged database, models, settings and dependencies. Documentation updates
are outside the runtime/test hash inventory; no application edit followed testing.

| Verification | Actual result | Evidence under `tests/results/` |
|---|---|---|
| Newly reproduced failures | Before: 6 failures in 9 tests; expanded after: 12/12 pass | `completion-quality2-focused-before.json`, `completion-quality2-focused-after-v3.json` |
| Final focused suite | 190/190, zero failures/errors/skips; 682.771 s | `completion-quality2-final-regression/focused.json` |
| Final full suite | 375/375, zero failures/errors/skips; 1,455.358 s | `completion-quality2-final-regression/full.json` |
| Browser suites | Chat, attachments, drawings, scrolling, composer and reviewer all pass | `completion-quality2-final-browser/commands.json` |
| Live measurement jobs | All seven commands completed with exit code zero | `completion-quality2-final-live/commands.json` |
| Tables | 5/5 development, 6/6 historical | `completion-quality2-final-live/table-*.json` |
| Book / native drawing smoke | 5/5 and 7/7 | `completion-quality2-final-live/book.json`, `drawings.json` |
| Complete-context probes | Four completed; required terms present; no execution errors | `completion-quality2-final-live/complete-context.json` |
| Performance | Sixteen total baseline/candidate cold/warm observations completed without errors | `completion-quality2-final-performance/`, `completion-quality2-final-qa-performance/` |

Focused tests overlap the full suite; do not add the two counts as unique tests.
Live command exit zero means the measurement finished, not that every threshold
passed. All 40 exposed retrieval answers matched persisted output with no
recorded execution errors.

| Exposed metric | Previous snapshot | Current snapshot |
|---|---|---|
| Retrieval hit/recall/MRR/NDCG, 20 measured cases | 0.90 | 0.95 |
| Correct route | 40/40 | 40/40 |
| Correct exact-tool result | 10/10 | 10/10 |
| Expected answer-term presence | 29/30 | 29/30 |
| Citation validity | 28/28 measured | 24/24 measured |
| Frozen abstention proxy | 4/10 | 7/10 |
| Structured planner validity / scope | 1.00 / 0.65 | 1.00 / 0.55 |
| Native planner validity / scope | 0.75 / 0.60 | 0.70 / 0.55 |

These cohorts are already exposed, including files named `held_out`; they are
regression/development evidence, not a new independent holdout. Citation
denominators differ. Planner code was unchanged in this continuation and both
modes remain unqualified. Never relax graders or thresholds to hide these results.

Matched timing details are in the follow-up report. The recovered approver answer
costs 3.689/2.074 seconds cold/warm versus 1.729/1.461 seconds for the old refusal.
The ridge answer is 4.110/2.274 seconds versus 4.171/2.477 seconds. Existing summary
timings are mixed. Two cases per cache state cannot support p95 or a general
speedup claim. Baseline source was reconstructed and verified against all 157
entry hashes; it was not a pre-edit checkout copy. OS caches are uncontrolled,
first release is a server delta, and model residency is not peak GPU memory.

## Separate acceptance status

| Workstream | Status at handoff | Still needed |
|---|---|---|
| Engineering regressions and browser behavior | Passed | Rerun after any further source changes |
| Baseline, source binding and frozen constraints | Passed | Maintain manifests and isolated test state |
| Evidence contract and guarded release | Passed within tested scope | Preserve protections while improving useful answers |
| Targeted abstention/entity and bounded QA fixes | Passed within targeted scope | Resolve broader failures below |
| Routing and exact table tools | Passed on exposed/development checks | Fresh independent quality assessment |
| Experimental planner promotion | Not Qualified | Meet unchanged qualification gates; retain current production routing |
| Full-document synthesis and teaching | Not Qualified | Establish audience, analogy, completeness and follow-up quality |
| Native P&ID development | Passed on limited development checks | Genuine real-sheet qualification; no real precision/recall claim yet |
| Offline independent-review infrastructure | Passed on synthetic engineering checks | Genuine enrollment, assignments and submissions |
| Matched performance measurement | Completed | Larger controlled samples for broader performance claims |
| General automated answer-quality qualification | Not Qualified | Remaining fixes plus genuinely unexposed independent evaluation |
| General independent human acceptance | Pending | Eligible reviewers, complete assessments, reconciliation |
| Real P&ID independent human acceptance | Pending | Qualified independent annotations, frozen truth, metrics and sign-offs |
| Release-owner approval | Pending | Genuine owner decision after required gates pass |
| Remote/network review | Not Implemented | Outside the required offline workflow |

## Remaining failures and next engineering work

The current exposed run has five case IDs with unmet metrics:

1. `long_chronicle-2`: expected answer fact is missing; the final answer abstains.
2. `cargo_registry-4`: the abstention proxy fails; neighboring H-501/H-502
   assignments are returned with a generic caveat. Investigate question scope
   and partial-answer relevance beyond the current narrow identifier helper.
3. `poisoned_catalog-2`: the abstention proxy fails despite a source-exact
   “No access credentials are listed” statement. Inspect semantics and proxy
   limitations separately; the unchanged score remains failed.
4. `cargo_registry-2`: the abstention proxy fails despite a source-exact
   “H-503 has no recorded assignee” statement. Apply the same distinction.
5. `expedition_notes-1`: retrieval-hit metric is zero despite a cited section
   answer. Inspect ranked-file accounting and source acquisition before deciding
   whether this is retrieval behavior or evaluator observability.

Use `completion-quality2-final-live/retrieval-historical.json` for full answers,
claims, acquisition details and traces. Preserve the raw failures. The historical
question/source fixtures are in `tests/evaluation_cases.json`.

Also remaining: generic verification caveats after otherwise useful supported
answers; false rejection of some supported paraphrases with semantic review off;
teaching/analogy/audience-format completeness; and large-document or ambiguous
multi-file questions that cannot use bounded complete-context recovery. Improve
these without increasing limits or using topic overlap as proof of a relationship.

Known compatibility/test limitations: legacy count API `label: "Exact"` remains
for stored/API compatibility; new clients must use `display_label` and independent
assurance fields. The offline ledger never promotes live counts. A separate
privilege-dependent Windows file-symlink probe was previously skipped; the
directory-junction rejection check passed. This is distinct from the current
375-test suite, which has no recorded skips.

Suggested continuation order: reproduce the above cases on the frozen snapshot;
record new focused failures before edits; improve answer relevance/false refusal
and synthesis without changing the grader; then rerun focused tests followed by
the complete suite on the final source. Re-run live/browser verification and
serial performance as appropriate. Do not spend another full run merely to
recreate already completed evidence for this unchanged snapshot.

## Frozen operating boundaries and continuation commands

Keep `llama3.2:3b` as the sole reasoning model, `embeddinggemma:latest` as the
embedding model, semantic claim review **off**, context **16,384**, text-model
concurrency **1**, retrieval rounds **2**, planner decisions **4**, tools **8**,
and bounded answer repairs **1**. Preserve all other existing budgets, security
boundaries and automated acceptance thresholds.

Actual database: `../data/stage9/chat.db`, SQLite **PRE_ACTIVATION**, zero live
files at read-only inspection. SHA256:
`4d32af68a9b4fbc55f7b2ace17b5fbe5c95e7cf8ddd5c67c0361399ed28d5a72`.
Do not modify it, migrate it, change deployment/network settings, enable
semantic review, download another model, or use external AI. Use isolated fixtures.

For a future changed candidate, run from Stage 9, with a new immutable result path:

```powershell
$handoffRun = Get-Date -Format 'yyyyMMdd-HHmmss'
& '..\.venv\Scripts\python.exe' -B tests/completion_manifest.py --output "tests/results/resume-$handoffRun-before.json"
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase regression --output-dir "tests/results/resume-$handoffRun-regression"
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase browser --output-dir "tests/results/resume-$handoffRun-browser"
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase live --output-dir "tests/results/resume-$handoffRun-live"
& '..\.venv\Scripts\python.exe' -B tests/completion_manifest.py --output "tests/results/resume-$handoffRun-after.json"
```

Inspect each exit code and result before continuing; source mutation invalidates
snapshot claims. The regression phase runs focused checks before the full suite.
Keep inference workloads sequential. For new performance comparisons, preserve
and hash a new isolated pre-edit baseline first; do not silently compare against
the old reconstruction as if it were the new immediate predecessor. The existing
benchmark commands are recorded verbatim in the completed `commands.json` files.
Some isolated Windows tempfile tests previously required sandbox escalation;
use the tool's approval mechanism if that restriction recurs, never redirect
tests to the live database to bypass it.

## Human work that automation cannot finish

Follow the frozen protocol in `review/protocol-v1.json` and the complete
[operator instructions](review/README.md). A genuine owner must verify reviewer
identity, independence, qualifications, conflicts and key fingerprints. Humans
generate their own keys and attestations; do not reuse synthetic demo identities.

The general track needs independently curated, unexposed material frozen before
candidate evaluation: at least 120 questions across the required twelve
categories, two independent primary reviews and qualified adjudication of material
disagreements. Apply all frozen support, usefulness, directness, completeness,
abstention and refusal thresholds. The 120-prompt development workbook is not
independent acceptance material.

The P&ID track needs at least 20 eligible original sheets, at least 30 truth
instances per evaluated symbol class and five sheets per evaluated drawing type,
independently annotated by qualified experts. Preserve original source/revision
scope, reconcile exhaustive annotations, freeze truth, then measure predictions.
Do not expose model predictions to primary annotators or invent real ground truth.
Undersampled strata stay Not Qualified; safety violations cannot be averaged away.

Use the CLI sequence documented in the README: key generation, owner store
initialization, genuine enrollment, evaluation freeze, scoped assignments,
encrypted export, reviewer-local inspection, signed submission/import,
adjudication, drawing truth freeze/measurement, status and audit. Keep review
storage separate from production. The owner may approve only after real gates
pass and must enter their own approval. Until then both human tracks and release
approval remain **Pending**.
