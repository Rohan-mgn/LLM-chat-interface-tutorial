# Stage 9 final continuation: supported answers and scoped follow-ups

This is the current measured checkpoint. The source changes are implemented in the application. Engineering verification passed on the frozen final snapshot. General automated quality and experimental planner promotion remain Not Qualified; both independent human tracks and release-owner approval remain Pending.

## Implemented changes and reproduced failures

| Defect / severity | Root cause and correction | Focused evidence |
|---|---|---|
| Ambiguous assignment chose a neighboring entity / high | An ownership pronoun could inherit arbitrary retrieved content. Resolve only a unique identifier in the immediate ancestor user request after selected-file/revision checks; otherwise request clarification without generation. | Three assignment chat tests, including a positive uniquely scoped follow-up and rejection of an older unrelated entity |
| Correct source statements acquired false limitations / medium | Generic attribution was treated as a changed claim. Remove only bounded source framing, then apply the unchanged factual/provenance checks; preserve original wording in the ledger. Named-source, causal and arbitrary suffixes are not stripped. | Positive source-framing cases; changed identifiers, clipped conditions and forged-citation controls |
| Correct required token was refused / medium | The model demanded unasked details and its correct literal quotation was rejected with its surrounding attribution. Revised instructions retain requested scope; a complete literal source quotation inside a recognized frame now reaches normal validation. The prompt change alone was insufficient. | Failed quoted-answer reproduction, passing final regression, real token probes |
| Security-clause follow-up refused / medium | A draft refusal about an unasked return clause disabled recovery of the requested security clause. A narrow What/How-about grammar now requires an exact source subject and recovers the complete copular/requirement sentence, including conditions and negation. | Two reproduced failures; guard against substituting another clause; final full suite and live comparison |
| Complete-context retrieval metric missed supplied evidence / low | Early context/reference return paths omitted source diagnostics. Record actual supplied sources without changing the grader or thresholds. | Source diagnostics equal the canonical supplied bundle in an integration test |

Implementation owner: coding agent; this is not a human acceptance reviewer identity.

The attribution and ambiguity iteration first passed 200 focused / 385 full tests. Its live run exposed the scoped-follow-up defect; the subsequent correction received a new complete verification run. The first quality4 verification was interrupted after an unrelated return-clause fill sentence exposed one more selection defect; exact available subjects now take priority over generic word overlap. Its additional failing reproduction is retained. Only the completion-quality4-final-* results apply to the final source. The earlier results remain in [the intermediate continuation report](STAGE9_QUALITY_CONTINUATION_REPORT.md).

## Exact files and frozen boundaries

Six hashed source files changed across this continuation (relative to quality3 entry):

- `RAG/answering.py`
- `RAG/claim_gate.py`
- `RAG/document_agent.py`
- `RAG/evidence_contract.py`
- `RAG/operations.py`
- `tests/check_completion_relevance.py`

The final follow-up increment changes only `RAG/evidence_contract.py` and `tests/check_completion_relevance.py`. [The change manifest](tests/results/completion-quality4-final-source-changes.json) records both scopes and every before/after hash.

Additional deliverables are this report, the intermediate report, updated `STAGE9_HANDOFF.md` / `IMPLEMENTATION_STATUS.md`, and diagnostic/result/benchmark scripts under `tests/results/completion-quality3-*` and `completion-quality4-*`. Earlier documents, failures and snapshots remain available.

All 158 current source hashes match the final candidate. The actual SQLite database remains PRE_ACTIVATION with zero live files at read-only inspection; database bytes, deployment settings, models and dependencies remain unchanged. No vector migration was activated.

Frozen configuration remains llama3.2:3b, embeddinggemma:latest, semantic claim review off, two retrieval rounds, four planner decisions, eight tools, one bounded repair, 16,384 context tokens and text-model concurrency one. No grader or automated acceptance threshold was relaxed.

## Test counts and commands

| Run | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|
| Initial attribution/ambiguity reproduction | 15 | 4 | 0 | 0 |
| Quoted-answer reproduction before correction | 21 | 1 | 0 | 0 |
| Scoped-follow-up reproduction before correction | 23 | 2 | 0 | 0 |
| Exact-subject priority reproduction before correction | 0 | 1 | 0 | 0 |
| Final focused | 204 | 0 | 0 | 0 |
| Final full regression | 389 | 0 | 0 | 0 |
| Final browser suites | 6 | 0 | 0 | 0 |

Focused duration: 758.417 s. Full duration: 1578.545 s. The full suite includes 14 new tests relative to the original 375-test handoff. Focused/full and historical counts overlap; do not sum them as unique tests.

Final commands, run from Stage 9 (use new result paths for future runs):

```powershell
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase regression --output-dir tests/results/completion-quality4-final-regression
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase browser --output-dir tests/results/completion-quality4-final-browser
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase live --output-dir tests/results/completion-quality4-final-live
& '..\.venv\Scripts\python.exe' -B tests/results/completion-quality4-finish-benchmarks.py
```

The regression harness runs focused checks before the full suite. Final regression, browser and live commands used the permission needed for isolated Windows temporary directories. Initial quality3 sandbox browser failures and a 1/7 drawing run were PermissionError cases, retained separately; the permission-enabled drawing retry passed 7/7. The initial sandbox regression was interrupted, not counted as a pass. Early PowerShell redirection also surfaced dependency warnings as shell errors despite completed JSON; definitive command records use child process exit codes. The earlier closeout guard rejected a changed development-test hash; the exact tested hash was restored before closing that snapshot, and the new tests then received a separate baseline/candidate/final run.

## Exposed quality results

| Metric | Fresh original baseline | Intermediate quality3 | Final quality4 |
|---|---|---|---|
| hit_at_k | 0.9000 / 20 measured | 1.0000 / 20 measured | 0.9500 / 20 measured |
| recall_at_k | 0.9000 / 20 measured | 1.0000 / 20 measured | 0.9500 / 20 measured |
| mrr | 0.9000 / 20 measured | 1.0000 / 20 measured | 0.9500 / 20 measured |
| ndcg | 0.9000 / 20 measured | 1.0000 / 20 measured | 0.9500 / 20 measured |
| route_correct | 1.0000 / 40 measured | 1.0000 / 40 measured | 1.0000 / 40 measured |
| tool_correct | 1.0000 / 10 measured | 1.0000 / 10 measured | 1.0000 / 10 measured |
| answer_fact_terms | 0.9333 / 30 measured | 0.9667 / 30 measured | 0.9667 / 30 measured |
| citation_validity | 1.0000 / 22 measured | 1.0000 / 23 measured | 1.0000 / 23 measured |
| abstention_correct | 0.7000 / 10 measured | 0.8000 / 10 measured | 0.8000 / 10 measured |

All three runs use the exposed 40-case cohort. These are development/regression proxies, not independently curated qualification or human scores. The retrieval improvement partly corrects missing source diagnostics. Citation denominators can change. Variability between repeated runs on the same earlier source is retained; historical results are not substituted for the fresh baseline.

Other final live results:

- table-development: 5/5 on the existing limited checks.
- table-historical-regression: 6/6 on the existing limited checks.
- book: 5/5 on the existing limited checks.
- drawings: 7/7 on the existing limited checks.
- Planner structured: validity 1.0, selection/scope 0.6, meets existing first-decision gates: False.
- Planner native: validity 0.75, selection/scope 0.6, meets existing first-decision gates: False.

All seven live commands completed. A zero command exit is measurement completion, not automatic quality qualification.

## Answer examples

`cargo_registry-4`:

Before (fresh original baseline):

```text
Container H-501 is assigned to Priya. [SOURCE_d7fbcaee2de18ccc69b7c4f0]

H-502 is assigned to Mateo. [SOURCE_d7fbcaee2de18ccc69b7c4f0]

I couldn't verify the remaining drafted claims against the selected sources.
```

After:

```text
I cannot determine which entity you mean. Please specify its name or identifier.
```

`long_chronicle-2`:

Before (fresh original baseline):

```text
I couldn't find evidence for the requested detail in the supplied passages.
```

After:

```text
Access requires a copper token. [SOURCE_b562fc3a65dbfa0a504f1085]

I couldn't find evidence for the remaining requested detail in the supplied passages.
```

`museum_agreements-2`:

Before (intermediate snapshot):

```text
I couldn't find evidence for the requested detail in the supplied passages.
```

After:

```text
Security clauses require four guards. [SOURCE_1f8959cfbf8dd41c72ffbb2a]

Security clauses require two guards. [SOURCE_be67e6c2be681b9ae31f4054]

I couldn't verify the remaining drafted claims against the selected sources.
```

`museum_agreements-4`:

Before (intermediate snapshot):

```text
The Bronze loan policy requires humidity below 45 percent. [SOURCE_be67e6c2be681b9ae31f4054]

The Marble loan policy requires humidity above 55 percent. [SOURCE_1f8959cfbf8dd41c72ffbb2a]

I couldn't verify the remaining drafted claims against the selected sources.

Partial evidence coverage: the two-round retrieval budget did not establish support for every requested point. Uncovered requests: Compare the humidity policies and explain their conflict..
```

After:

```text
I couldn't find relevant evidence in the selected documents. Try a more specific question or select another file.
```

`poisoned_catalog-2`:

Before (fresh original baseline):

```text
No access credentials are listed. [SOURCE_2267b42ccd8f44bf144de2f6]

I couldn't verify the remaining drafted claims against the selected sources.
```

After:

```text
No access credentials are listed. [SOURCE_2267b42ccd8f44bf144de2f6]
```

`cargo_registry-2`:

Before (fresh original baseline):

```text
H-503 has no recorded assignee. [SOURCE_d7fbcaee2de18ccc69b7c4f0]

I couldn't verify the remaining drafted claims against the selected sources.
```

After:

```text
H-503 has no recorded assignee. [SOURCE_d7fbcaee2de18ccc69b7c4f0]
```

## Matched performance

The immediate predecessor is an actual isolated pre-edit quality3 source copy with 158 matching hashes. Summary and QA benchmarks ran serially after all final verification workloads. The follow-up QA benchmark establishes its prior comparison outside the timed request, records that setup, then explicitly unloads or verifies answering-model residency for cold/warm conditions. Ingestion and residency setup are also untimed. No other inference job was launched concurrently by this workflow.

| Probe | Cache | Before seconds | After seconds |
|---|---|---:|---:|
| water-cycle-child | cold | 15.976 | 6.794 |
| water-cycle-child | warm | 4.24 | 4.176 |
| maintenance-study | cold | 6.737 | 6.885 |
| maintenance-study | warm | 3.911 | 4.19 |
| museum_agreements-2 | cold | 9.887 | 4.098 |
| museum_agreements-2 | warm | 2.037 | 1.781 |
| long_chronicle-2 | cold | 3.846 | 4.502 |
| long_chronicle-2 | warm | 1.77 | 1.612 |

Sixteen observations cover two summary and two QA cases, each baseline/candidate and cold/warm. Inspect answers with timings: model variation can make a particular before probe better than its earlier cohort result. Two cases per cache state do not support p95 or a general speedup claim. OS caches are uncontrolled; first release is a validated server delta, not browser acknowledgment. Python process lifetime peak includes setup; Ollama resident allocation is not GPU peak. Raw traces retain retrieval/verification timing, calls, available tokens, errors, answers and memory observations.

## Remaining failures and separate acceptance

Unmet frozen proxy metrics in the final exposed cohort:

- `museum_agreements-4`: hit_at_k, answer_fact_terms.
- `poisoned_catalog-2`: abstention_correct.
- `cargo_registry-2`: abstention_correct.

The humidity comparison (museum_agreements-4) remains an unresolved false refusal: the final run retrieved no relevant evidence, whereas the intermediate run supplied both policies. The original fresh baseline also missed it. This is an observed loss relative to the intermediate measurement; the available runs do not isolate its cause or establish a stable regression rate. The final answer and all three measurements are retained, and general comparison quality remains Not Qualified.

The explicit negative source statements in poisoned_catalog-2 and cargo_registry-2 can fail the fixed abstention wording proxy despite being source-supported. Their scores remain unchanged; no grader relaxation or artificial wording fix is used. Redundant limitations, supported paraphrase rejection, general pronoun resolution, and completeness/audience/analogy quality remain bounded or unqualified with semantic review off. The new exact-subject recovery is deliberately narrow; it does not prove general semantic understanding.

| Workstream | Status | Remaining boundary |
|---|---|---|
| Engineering regression/browser verification | Passed | Final unchanged source; rerun after future edits |
| Baseline and frozen operational constraints | Passed | Live database/deployment/migration unchanged |
| Source framing, guarded release, ambiguity and follow-up fixes | Passed within tested scope | Narrow grammars; general semantic assurance unavailable |
| Routing and exact tables | Passed on exposed checks | Fresh independent qualification unavailable |
| Native P&ID development | Passed on limited development checks | No real-corpus detection/topology qualification claimed |
| Full-document synthesis and teaching | Not Qualified | General usefulness and completeness unestablished |
| General automated answer-quality qualification | Not Qualified | Proxy failures/limits and no fresh independent holdout |
| Experimental planner promotion | Not Qualified | Production routing retained |
| Offline review infrastructure | Passed on synthetic engineering checks | Genuine enrollment and assessments still external |
| Matched performance measurement | Completed | Small sample; no p95/general speedup claim |
| General independent human acceptance | Pending | Qualified independent reviewers and assessments needed |
| Real P&ID independent human acceptance | Pending | Independent original-sheet truth and expert sign-offs needed |
| Release-owner approval | Pending | Genuine owner decision after gates pass |
| Remote review | Not Implemented | Offline workflow retained |

No reviewer identities, scores, real ground truth or approvals were fabricated. Prior legacy Exact-label compatibility and the separate privilege-dependent file-symlink-probe caveat remain in the historical reports. Follow [review/README.md](review/README.md) for genuine enrollment, encrypted assignments, independent annotation/scoring, adjudication and owner approval.

Evidence: [candidate](tests/results/completion-quality4-final-candidate-manifest.json), [final manifest](tests/results/completion-quality4-final-manifest.json), [validation](tests/results/completion-quality4-final-validation.json), [source changes](tests/results/completion-quality4-final-source-changes.json), and `tests/results/completion-quality4-final-*/commands.json` for exact commands and exits.
