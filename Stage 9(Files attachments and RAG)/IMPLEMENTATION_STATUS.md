# Stage 9 implementation status

## Compact labels, shared title cells and multiple drawing numbers

`drawing-native-v8` recognizes joined labels such as `DWG.No.`, `JOB No.` and
company-prefixed `DRG. No.`. Ruled cells also use straight polyline borders and
small CAD border gaps. Shared project/drawing-title cells are split at their
labels so neither answer includes the other label or value. Reference-drawing
tables are excluded from the current drawing identity.

Segmented drawing numbers retain their source components and are displayed with
hyphens; an adjacent labeled sheet column is retained as `SHT` plus its value.
Company-prefixed drawing numbers are reported separately with their source label,
instead of being confused with the primary drawing number. Native facility and
location headings can be read from a client cell aligned with an otherwise
identified JOB/DWG/REV title block. No document names or expected values are
hardcoded into extraction.

Visually checked results for the new PDFs:

| Field | `5. 1134-C 1.pdf` | `6214-B-13241-001-VER-C0300.pdf` |
| --- | --- | --- |
| Project | MNW PROCESS PLATFORM BOMBAY HIGH FIELD | LIFE EXTENSION OF WELL PLATFORM-03 |
| Drawing title | PIPING AND INSTRUMENTATION DIAGRAM FUEL GAS CONDITIONING SKID | PIPING & INSTRUMENTATION DIAGRAM FIRE FIGHTING SYSTEM WI-2 WELL PLATFORM |
| Project/job number | 4937 (`JOB No.`) | 6214 (`NPCC JOB No.`) |
| Drawing number | 1134-C | LEWP-B-170-1141 SHT001 |
| Revision | 6 | 3 |

The NPCC drawing number is separately reported as `6214-B-13241 SHT001`.
`A792-170-16-47-1002` belongs to the reference-drawings table and is not this
drawing's number. `page_12.pdf` retains the previously verified five fields.
Restart Stage 9 and ask again; the versioned extraction cache refreshes without
re-uploading or embedding re-indexing. Historical answers remain unchanged.

`tests/check_drawing_layouts.py` covers compact labels, polyline borders, separate
title bands, reference-table exclusion, and combined streamed/saved chat evidence
for all three PDFs. Set `DRAWING_LAYOUT_FIXTURE_DIR` to their directory to enable
the supplied-file test.
Validation: all 50 tests across layouts, selection, OCR, metadata, drawing analysis
and drawing safety passed with all supplied-file fixture settings enabled.
Supplemental worker checks for pages 16, 17 and 19 also matched their previously
verified five fields. The full repository and browser suites were not rerun.

## Current attachment scope and mixed title blocks

Drawing requests now prioritize an explicit selected filename, then PDFs attached
to the current message. A generic question no longer silently narrows multiple
selected PDFs to the previous drawing. Explicit follow-ups can reuse the prior
scope; named follow-ups retain the requested metadata fields while changing the
source. A named PDF that is not selected produces a clarification instead of an
answer from another drawing. Changing documents resets the default page to 1.

`drawing-native-v7` supports `DWG NO` and `JOB CODE`, retains parenthesized drawing
identifiers, and distinguishes `OWNER DWG NO` from the primary drawing number.
A prominent standalone project heading is supported within a ruled title-block
cell immediately above a labeled drawing-number row. Same-cell values accommodate
small font-box overlap with the borders. Missing title-block fields can use OCR
even when other fields have native text. Native words take precedence at overlapping
coordinates, so native `PART 1` cannot become OCR `PART I`. Mixed evidence retains
source coordinates and OCR provenance; revision-table checks run after merging.

The supplied `page_12.pdf` was visually checked and yields:

- Project: `SAKURA PROJECT`
- Drawing title: `PIPING & INSTRUMENTATION DIAGRAM BATTERY LIMIT DIAGRAM PART 1`
- Project number: `0-8988-20-0000` (explicitly identified as `JOB CODE`)
- Drawing number: `D-A000-1225-0101 (A000)`
- Revision: `1A`

The separate owner drawing number is `MTP/CAV/P902/70000/009`; it does not replace
the primary drawing number. The previously supplied C20001 drawing still yields
the four verified values below and no separately labeled project number.
Restart Stage 9 and ask again with the intended PDF selected; versioned caches
refresh extraction without re-uploading or embedding re-indexing.

`tests/check_drawing_selection.py` covers attachment precedence, explicit filename
precedence, missing selections, ambiguous generic questions, named follow-ups,
native/OCR word merging, and streamed/saved evidence for the supplied page 12.
Set `DRAWING_MIXED_FIXTURE` to that PDF to enable its real-file regression.
Validation: all 46 focused checks passed across selection, OCR, metadata, drawing
analysis and drawing safety, with all three real-file fixture settings enabled.
The first run's only failure was an assertion expecting an unescaped filename
in Markdown; the saved answer and evidence were correct. That assertion was
corrected and the real-file test passed on rerun. The full repository and browser
suites were not rerun for this change.

## Outlined title-block lettering and local OCR

`drawing-native-v6` adds a bounded Windows OCR fallback when native extraction
finds no usable metadata. It locates labels in the lower-right page region and
reads a tighter ruled title-block region. Four joined borders are required for a
cell, so strokes inside outlined letters cannot masquerade as table boundaries.
The standalone `TITLE` label is supported alongside `DRAWING TITLE`.

The supplied `C20001-HS-NQL-PID-2077.pdf` yields:

- Project: `NEW LQ & REVAMP AT NQ COMPLEX (NLRNC-RT2) PROJECT`
- Drawing title: `PIPING AND INSTRUMENTATION DIAGRAM LQ & TG SPRINKLER SYSTEM LEVEL 1 NQL PLATFORM`
- Drawing number: `C20001-HS-NQL-PID-2077`
- Revision: `1`
- Project number: unresolved; no separate labeled project-number value was found.
  The drawing-number prefix is not substituted for an absent field.

OCR runs locally using the Windows English language pack and the platform-specific
bindings pinned in `requirements-drawing.txt`. It retains page coordinates,
source IDs and OCR provenance; responses disclose that transcription came from
OCR. This is not full-page OCR or independent verification of engineering content.
The worker's existing process, memory and time limits still apply. Unsupported
platforms or missing OCR support produce an explicit availability explanation.

Restart Stage 9 to load the new worker module and its reload watch entry, then ask
the question again. Versioned caches invalidate older extraction results;
unavailable OCR attempts are retried after support is restored. Re-uploading or
embedding re-indexing is unnecessary, and historical answers are not rewritten.

For the real-file chat regression, set `DRAWING_OUTLINE_FIXTURE` to the supplied
PDF and run `tests/check_drawing_ocr.py`. Set `DRAWING_FIXTURE_DIR` to the earlier
page-PDF directory to include those cases in `tests/check_drawing_metadata.py`.

Validation: all 40 tests across OCR, metadata, drawing analysis and drawing safety
passed with both real-file fixture settings enabled. Additional worker checks for
pages 16, 17 and 19 matched their visually verified metadata, completing coverage
of the earlier pages 13 through 23. `pip check` reported no broken requirements.
The standalone reload check passed every restart and ignore assertion, including
the new OCR module; its exit was nonzero because sandbox permissions prevented
stopping its temporary server. The verified test process tree was subsequently
stopped with elevated permissions and its isolated fixture removed.
The full repository and browser suites were not rerun for this change.

## Overprinted title blocks and drawing sheet identifiers

The `drawing-native-v5` extractor removes overlapping identical native glyphs
before assembling text. Repeated words at different coordinates remain intact.
Drawing numbers retain a same-line `SHT`/`SHEET` suffix inside the ruled drawing
number cell, including its source word IDs and complete evidence bounds.
Conflicting suffixes remain unresolved; revision values come from their own cell.

The supplied page_18.pdf now yields all five title-block fields without duplicated
text. Pages 20/21 retain `000014 SHT1`/`000014 SHT2`, and pages 22/23 retain
`000015 SHT1`/`000015 SHT2`, with the original `GP3201-G41-PA081-` prefix.
Native worker checks against pages 13 through 23 preserve the other verified fields.
Restart Stage 9 and ask the question again: the versioned cache automatically
re-extracts existing uploads. Embedding re-indexing is unnecessary. Previously saved
answers and their historical evidence are not rewritten.

Regression coverage includes overprinted text, legitimate repeated words, sheet
suffix provenance, conflicting suffixes, old-cache replacement, and streamed/saved
chat answers. To include the five supplied PDF regressions, set
`DRAWING_FIXTURE_DIR` to their directory before running `check_drawing_metadata.py`.
All 34 tests across metadata, drawing analysis and drawing safety passed, including
the supplied PDF chat cases. Four metadata tests initially hit sandbox temporary
directory permissions and passed when rerun outside the sandbox. The full repository
suite and browser suites were not rerun for this extraction-only change.
The older full-suite counts below describe their original checkpoints.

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

## Earlier quality4 verification

The final continuation passes **204 focused tests, 389 full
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

## Historical checkpoints

This is an implementation checkpoint, not a completion claim. Changes are confined to Stage 9.

Evidence/drawing implementation is in progress. The original **253-test baseline**
was reproduced before edits, with unchanged runtime hashes across an interrupted
run and its resumed cases. The first integrated run completed **270 tests: 267
passed and 3 failed**. After corrections, the full run passed **282 tests**,
with zero failures/errors/skips and unchanged runtime hashes. The final two
answering corrections then passed **104 affected tests** in isolation and were
promoted byte-for-byte. These are separate runs, not a single 284-test result.
See `tests/results/evidence-drawing-final-regression.json` and
`tests/results/answer-corrections-integration.json`.
The latest continuation adds scoped review-draft restoration, unresolved-item
controls, deterministic conflict disclosure and English number-word guarding.
The final answering/reference run passed **40 tests**. The preceding 64-case
affected run had one mock-instrumentation assertion failure; the corrected
10-case claim suite passed with identical runtime hashes. See
`tests/results/stage9-continuation-verification.json` for the separate-run audit.
Desktop/mobile drawing and attachment browser checks pass. Frozen production
probes score **5/5 book questions** (baseline 2/5) and **7/7 P&ID questions**
(baseline 0/7). These are development term/page checks, not human quality acceptance.
See [the implementation and capability report](EVIDENCE_DRAWING_DELIVERY.md).
The earlier [253-test report](tests/results/table-comparisons-final-regression.json)
remains historical evidence, not a result for the new drawing implementation.

## Live storage and baseline

Current-checkout note: `../data/stage9/chat.db` is absent in this continuation.
The cutover statements below describe the saved prior-session reports, not a new
live-state verification. This session used isolated fixture databases only.

- Original regression baseline: 104 tests passed in 52.752 seconds.
- Pre-cutover storage regression: 157 tests passed in 219.732 seconds, with unchanged source hashes during the run.
- Native environment: Windows 11, Python 3.14.3, LanceDB 0.40.0.
- Last recorded live backend: **LanceDB, CUTOVER_ACTIVE, epoch 1**. The verified cutover transferred 63 sources across four files without re-embedding. One conversation and 11 messages, document records, branches and citations matched the verified backup. SQLite integrity and foreign-key checks passed.
- `tests/results/live-cutover.json` and `storage-cutover-acceptance.json` record the actual transition and its acceptance evidence.
- Model defaults and 16,384-token allocation remain unchanged. No models were downloaded.

## Milestone 1 - validated cutover; live cleanup pending

LanceDB is the sole active semantic retrieval engine. SQLite remains authoritative for application data, documents, source records and citations. SQLite FTS5 remains the lexical backend: a 13-query compatibility fixture matched 12 queries; Lance did not reproduce SQLite accent folding on the remaining query.

Implemented and exercised: filtered exact vector search, authoritative hydration, epochs and OS-backed leases, generation manifests, idempotent writes, crash recovery, deletion reconciliation, exact-digest rebuilding, current-data rollback, coordinated recovery metadata, maintenance and explicit retention-guarded finalization/retirement commands.

Legacy SQLite vector data is retained for rollback and receives no new active-backend embeddings. **Live finalization and backup retirement have not occurred.** They require at least 14 days of stabilization/retention and separate explicit decisions. Passing cleanup tests on fixtures does not complete this live milestone.

## Milestone 2 - incremental implementation

See [the attachment capability matrix](ATTACHMENT_CAPABILITIES.md) for separate
native extraction, calculator/code, OCR/vision and unsupported-format capabilities,
plus the implementation and acceptance evidence for every requested scenario.

Implemented:

- Source-revision capture before document tools/model work, per-conversation cross-process release gates shared with source mutations, bounded output queues and five-second ASGI send deadlines.
- Revocation cancels generation and discards unsent text. Only successfully server-emitted text is checkpointed and persisted; stopped responses cannot become completed reusable operations. ASGI send completion does not prove browser display.
- Eleven release/revocation tests passed, including a separate process deleting a source during an in-flight send, queued-output invalidation, permission changes, disconnects, replacement and finalization races.
- A versioned parser registry; native parsing runs in terminable workers. Windows workers have 512 MiB memory, 25-second CPU, 30-second wall, one-process and bounded-output limits.
- Existing PDF/DOCX/XLSX/CSV/text/image paths preserved. New PPTX extraction includes slide order, text, notes, tables, cached chart data and image metadata; visual interpretation is not inferred from these.
- A full 179-test parser/release/storage regression passed in 283.650 seconds with unchanged runtime sources.
- New source formats preserve lines and whitespace. Python uses AST inspection without execution; JSON/XML use safe structural parsing. JavaScript/TypeScript/CSS and YAML currently expose source text, not full semantic parsing.
- Direct slide/line/code-inspection tools and additive file capability metadata.

- Complete-document tasks now try all-or-nothing direct context first, using authoritative canonical blocks and the unchanged context budget. This works for parsed content even if semantic indexing is unavailable. Targeted QA still uses the existing retrieval path.
- Shared final-answer instructions preserve the original task, audience and format. Hierarchical notes carry the exact objective through each reduction, and summary cache keys include that task. Nine focused tests passed before the final regression.
- Versioned evidence diagnostics record source identity/fingerprint; a structural coverage map links source sections to substantive cited answer spans and explicitly leaves semantic completeness unverified. Missing links and partial extraction produce advisory text that is streamed and persisted identically.

Pending: qualification and production integration of the new bounded semantic planner/executor, full adaptive direct-context selection beyond current complete-document routes, complete shared tool/evidence contract, independent OCR and optional format processors, broader conversational-reference resolution beyond explicit answer points, and end-to-end attachment quality acceptance. Existing routing remains until the validated replacement is integrated.

The earlier combined regression passed **190 tests**, with zero failures/errors,
in 304.801 seconds including discovery. Runtime source hashes were unchanged.
See `tests/results/answering-verified-regression.json`.

The revised live development smoke test completed four requests, but **did not
pass answer-quality acceptance**. All four answers omitted citations and the
coverage check flagged zero linked sections. The direct child explanation also
used misleading hot-chocolate/gas and vapor-filled-bucket analogies. Expected
term presence is not factual correctness. Full outputs remain in
`tests/results/complete-context-revised.json`; initial routing failures are retained.

| Scenario | Hierarchical calls / total / first emission | Direct calls / total / first emission |
| --- | --- | --- |
| Child water-cycle lesson | 2 / 112.873 s / 79.368 s | 1 / 77.458 s / 30.095 s |
| Maintenance study guide | 2 / 107.489 s / 63.255 s | 1 / 112.124 s / 34.240 s |

These are single observations with overlapping regression work, not a stable
speedup claim. Reported input/output tokens were 1484/401 versus 1630/190 for the
water lesson and 1472/410 versus 1592/307 for the maintenance guide. Direct context
removes an intermediate call but carries more raw source metadata into generation.

## Measurements and limitations

- Development retrieval Hit@K/Recall@K/MRR/nDCG: 0.95238 for both storage backends (21 retrieval cases). Held-out: 0.85 (20 cases).
- Development median end-to-end latency: SQLite 13.340 s; Lance 16.351 s. Held-out: 10.926 s versus 12.219 s. Median model calls stayed at two. No answer-latency improvement is claimed.
- Numeric search benchmarks used 30 process-cold and 30 warm repetitions at 100, 1,000, 4,000 and selectively filtered 40,000 chunks. Top-30 rankings agreed. See VECTOR_STORAGE.md for latency/memory tradeoffs.
- Arrow-batched ingestion measured 289.926 MiB at 4,000 chunks and 335.418 MiB at 40,000, below the unchanged 512 MiB acceptance limit.
- Live answer-term/abstention checks are heuristics, not faithfulness proofs. Development abstention passed 5/9; held-out 6/10 for each backend.
- Windows native latest-version-hint rename warnings occurred despite passing manifest/visibility tests.
- No frontier-assistant reference outputs have been supplied; no equivalence or completed attachment-quality claim is made.

See [VECTOR_STORAGE.md](VECTOR_STORAGE.md) for commands and measured storage boundaries.

## Planner and tool-binding checkpoint

Implemented in RAG/planner.py and RAG/attachment_tools.py:
- Structured and native decision protocols; application-owned, capability-scoped tools.
- Four decision steps, eight-tool ceiling, two-search ceiling, one repair, cancellation
  and bounded deadlines. Failed summary calls remain counted across tool retries.
- Actual canonical reading, hybrid search, table inspection/calculation, code inspection
  without execution, and existing hierarchical processing.
- Per-turn file aliases and revision checks before/after every tool. Search results
  rehydrate text, locations and filenames from SQLite before planner exposure.
- Separate passage and deterministic-tool provenance; stable session citation labels.
- Thirteen tool-binding tests passed, including actual planner/executor integration,
  forged metadata, source changes, failed-attempt limits and exact calculations.

The first complete regression passed 214 tests in 367.841 seconds, with unchanged
runtime hashes. The final run after the hydration and label tests passed 216 tests in 373.484
seconds, with no failures/errors and unchanged runtime source hashes. Results
are in tests/results/planner-tools-final-regression.json.

The 40-decision development probe is complete. Structured decisions: 19/20 valid,
10/20 correct action/scope. Native: 8/20 valid, 7/20 correct. Frozen requirements
were 95% validity and 90% selection. Neither qualified, so **production routing
is unchanged**. Native argument failures, spreadsheet routing and prior-answer
references remain open problems. These are first-decision fixtures, not full
assistant acceptance or unsafe-execution measurements.

Compact evidence retained necessary locations and extraction warnings while
removing internal hashes/parser bookkeeping from prompts. Live direct probes
reported 909/907 input tokens versus earlier 1630/1592; elapsed observations were
113.840/81.343 seconds. Linked section coverage remained 0/3 and 1/3.
This is prompt-size reduction, not a quality or latency acceptance claim.

A further development-only citation-format example was evaluated with the same
two documents. Both still had 0/3 linked sections. The child explanation called
evaporation 'water turns into air'; the maintenance guide lacked a practice
question in its shutdown section and added an unsupported causal explanation.
The candidate was not adopted. Full outputs are retained in
tests/results/citation-candidate-live.json. Neither candidate nor baseline
demonstrates frontier-assistant answer quality.

See PLANNER_QUALIFICATION.md for thresholds, commands and integration gates.
Live status was rechecked: LanceDB, epoch 1, CUTOVER_ACTIVE. No finalization,
rollback, model change, dependency installation or production-data mutation
was performed in this checkpoint.

## Prior-answer reference implementation

Production follow-ups now resolve explicit ordinal points, bullets, items and
headings against a completed ancestor answer on the active branch. They do not
reinterpret answer point two as document section two. The original selected
section is retained when the prior operation had one.

Prior wording is an unverified topic, never new source evidence. Current selected
file identities and saved citation relationships are validated again. Missing
citations, changed documents and ambiguous structures fail safely. Exact
calculations/counts are not converted into approximate retrieval answers.

Thirteen focused tests passed, covering nested lists/code fences, ambiguity,
branch siblings, deleted citation relationships, explicit filenames, original
section scope and exact-operation safeguards. The runtime dependency is included
in run.py's existing explicit reload list.

The first live development probe used a controlled completed prior answer and
real installed embedding/chat models in an isolated PRE_ACTIVATION fixture. It
resolved the correct point, completed in 82.097 seconds and produced a relevant
restaurant analogy. It still omitted citations. Calls: one embedding, one
reranking and one final generation, with no rewriting/planning call. First
server emission was 39.147 seconds. Indexing took 3.824 seconds separately.
This single observation is not a storage comparison or general quality result.
See tests/results/answer-reference-live.json.

The direct-read optimization is implemented: valid saved citations are hydrated
from authoritative source rows, checked against the original section and current
turn revision, and packed through the same formatter as retrieved passages.
All required cited passages must fit or the existing retrieval fallback is used.
Seventeen focused tests passed, including prompt equivalence and an unavailable
semantic index with readable canonical citations. The pre-format-unification
full regression passed 231 tests in 313.485 seconds. The final shared-format
regression passed 233 tests in 317.925 seconds with unchanged runtime source hashes.

An initial direct-read observation reduced calls to one generation call, versus
one embedding, one reranking and one generation. Elapsed observations were
79.717 versus 82.097 seconds. It still omitted citations and confused producer/
consumer roles in its analogy. This is not a quality pass or a reliable speedup
claim. The prompt format was subsequently unified, and a paired comparison on
the same source identities was added to avoid that confound.

Current continuation file changes:
- RAG/answer_references.py: bounded answer-structure selection.
- RAG/operations.py: completed-branch lookup, citation validation and source hydration.
- RAG/document_agent.py: follow-up resolution, explicit unverified reference and direct-source acquisition.
- RAG/context_budget.py: shared all-or-nothing evidence-packing option.
- run.py: watches the new runtime module.
- tests/check_answer_references.py: structure, branch, authorization, budget and prompt-equivalence cases.
- tests/smoke_answer_reference.py: opt-in live probe and paired prompt fingerprints.
- README.md and IMPLEMENTATION_STATUS.md: usage, results and honest limitations.
- tests/results/answer-reference*.json: executed regression/live checkpoints; no reports claim full assistant acceptance.

No other stage, root README, tree_store.py, model, model context setting or
dependency was changed. No files were removed and no migration finalization
was performed.

## Deterministic comparison continuation

Implemented grouped differences, percentage changes, ratios and rankings in the
shared table engine and exposed them through the production table interpreter and
the separately qualified planner bindings. Verified numbers are rendered directly
from the tool result. Comparisons use exact fractions for averages before rounding;
zero baselines, absent groups and incomplete numeric aggregates are explicit.
Source-row manifests augment the existing file fingerprint and argument evidence.
See [TABLE_COMPARISONS.md](TABLE_COMPARISONS.md) for the contract and limitations.

Sixteen focused arithmetic/API/tool tests passed before full regression, including
source changes during calculation and exact averages. Three additional schema
failure-injection tests passed: document, vector and optional lexical schema batches
now roll back on failure and support retry. SQLite durability settings are unchanged.
One fixture-startup observation fell from 17.604 to 2.859 seconds after transactional
schema batching. Different concurrent workloads mean this is not a stable benchmark.

Live model interpretation is **not qualified**. The initial and warm production
interpreter probes each passed 0/5 new development cases. Initial requests also
exposed model-loading timeouts at the unchanged 25-second deadline. A development
candidate with required fields and grouping examples reached 5/5 on development,
then only 3/6 on a frozen separate holdout. It remains outside production. These
held-out failures were retained and were not used for further prompt tuning.
The general bounded planner is still disabled pending its own qualification.

The earlier paired follow-up result is now confirmed complete: identical final
generation prompts, retrieval 3 model calls / 55.842 seconds, direct reading 1 call /
24.021 seconds. Neither answer used a valid citation. These are single observations
with controlled prior answers, not a general quality pass or stable speedup claim.

This checkout lacked its virtual environment. The existing requirements-dev.txt and
requirements-vector.txt pins were installed into the workspace .venv using Python
3.14.6; requirement files and model selections were not changed. No live migration,
cleanup, backup retirement or production-data write was performed in this continuation.

The first complete continuation run executed 252 tests with zero assertion failures
but 17 Windows access-denied errors (parser temporary directories and a subprocess
pipe, including cleanup errors). This is a failed run, retained in
`tests/results/table-comparisons-regression.json`. A final run outside the sandbox
checks the same fixtures without changing application security or test assertions.

Final rendering now discloses every applied filter and matched-versus-examined
row count. A new API test confirms that a model-invented filter is visible in the
answer. This does not make the semantic interpretation correct and does not change
the failed held-out scores. No candidate prompt was promoted after holdout testing.

Final verification: all **253 tests passed** in 1244.399 seconds (1245.190 including
discovery), with zero failures, errors or skips and unchanged runtime source hashes.
The focused comparison suite passed 17 tests; the parser/subprocess permission
recheck passed 12. Reload checks passed for watched runtime files, excluded files
and process cleanup. The PowerShell wrapper reported a native-command error for
stderr warning output; the unittest result and structured report both confirm the
successful full run. The earlier access-denied run remains recorded as failed.
See `tests/results/table-comparisons-verification-summary.json` for linked results.

Both Stage 9 milestones remain unfinished: live storage finalization is pending,
and attachment-level interpretation, citations and final-answer quality have not
met acceptance. These changes do not establish frontier-model equivalence.
