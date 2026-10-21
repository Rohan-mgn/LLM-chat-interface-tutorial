# Stage 9 answer-quality follow-up

This iteration continues the root Stage 9 implementation specification. It
builds on the [previous completion report](STAGE9_COMPLETION_REPORT.md), whose
results remain valid for its own earlier snapshot. It does not grant release
approval or independent human acceptance.

## Changes and reproduced failures

Two fresh live probes reproduced the remaining defects before editing runtime
code:

| Exposed question | Before | Improved behavior observed in the targeted run |
|---|---|---|
| Who can approve changes to feeding time? | “I couldn't find relevant evidence” despite an explicit source statement | “The curator authorizes schedule changes.” with the authoritative source |
| What is the ridge elevation? | Returned a cable-car fact, then a generic verification warning | A narrow inability to establish the requested detail from supplied passages; no substitute cable-car answer |

The new development suite reproduced **six failures among nine tests** before
the fixes. It was expanded to twelve tests covering source isolation, context
limits and related equipment conditions; **12/12 passed** in the final preflight.
The expanded final regression results are reported separately below.

| Defect | Root cause | Implemented correction |
|---|---|---|
| Unhelpful substitute facts after an unanswered question | Recovery treated topic overlap as enough reason to replace a model's inability to answer | Detect an unavailable-detail draft and restrict recovery to an explicit requested relationship; otherwise return a narrow abstention |
| Valid answer lost on a paraphrased small-document question | Neither retrieval round met the lexical acquisition heuristic | For one selected document with a minimum topic/identifier connection, reuse the existing all-or-nothing complete-context budget after both retrieval rounds find no evidence |
| Neighboring entity facts appeared in an entity-specific answer | Recovery and accepted source-exact clauses did not distinguish requested identifiers from adjacent ones | Exclude statements explicitly about other identifiers for narrow entity questions; preserve multiple requested entities and broad procedure/summary content |
| Abstention produced a spurious missing-citation error | The post-release warning assumed every answer with retrieved sources must assert a document fact | Mark an empty factual ledger as abstention and suppress only that inappropriate warning; source/revision/authorization checks remain |
| Full supplied text still caused an “uncovered” lexical warning | Acquisition overlap was mistaken for final semantic completeness | Record complete readable-text acquisition separately from semantic completeness, retain raw retrieval diagnostics, and disclose partial extraction when present |

No refusal is accepted as proof that a fact is absent everywhere. The answer
states a limitation of the supplied passages. A false model refusal can still
recover a directly established requested copular relationship or an existing
explicit author/date field. General synonym understanding is not claimed.

The complete-context recovery does not add a retrieval round, repair attempt or
semantic-review call. It does not choose one file from several, send a truncated
document as complete, or treat image descriptions as literal document text. The
existing token, source-revision and selected-file gates apply. A previously
unanswered request may now make its normal generation call; that useful work
has a measurable latency cost.

## Frozen candidate and exact files

The [entry manifest](tests/results/completion-quality2-entry-manifest.json) and
[candidate manifest](tests/results/completion-quality2-candidate-manifest.json)
bind the before/after source. The candidate contains **158 hashed files**.
Database hash, models, environment settings and dependency versions match entry.
The actual database remains **SQLite PRE_ACTIVATION**, with zero live files.
No live migration, deployment change, additional model, download or external AI
call was introduced. Reasoning remains `llama3.2:3b`; embeddings remain
`embeddinggemma:latest`; semantic claim review remains off.

The limits remain two retrieval rounds, four planner decisions, eight tools,
one bounded answer repair, 16,384 context tokens and one concurrent text-model
request. No frozen automated acceptance threshold or grader was relaxed.

The seven changed/added hashed files are:

```text
RAG/claim_gate.py
RAG/document_agent.py
RAG/evidence_contract.py
main.py
tests/check_completion_relevance.py
tests/evaluate_rag.py
tests/verify_completion.py
```

[The change manifest](tests/results/completion-quality2-source-changes.json)
contains each before/after SHA256. The evaluation script now records claim
decisions, acquisition method and released-versus-persisted equality without
altering its scoring rules. The verification harness includes RAG and answer
reference suites in focused verification and supports an explicit isolated
baseline path for performance comparisons.

Additional deliverables are this report, the updated implementation-status link,
and immutable results/audit/benchmark scripts under `tests/results/completion-quality2-*`.
The previous status document is
[archived unchanged](tests/results/completion-quality2-prior-implementation-status.md).

## Verification

The final expanded focused, complete regression and live evaluations are running.
All six browser suites have passed on this candidate, with unchanged source and
database hashes. The complete suite retains the 1,000-interleaving storage
stress test and all previous security, migration, parser, drawing and release
checks. It uses isolated databases and does not activate the live cutover.

Commands, run from Stage 9:

```powershell
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase regression --output-dir tests/results/completion-quality2-final-regression
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase browser --output-dir tests/results/completion-quality2-final-browser
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase live --output-dir tests/results/completion-quality2-final-live
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase performance --baseline-path tests/.artifacts/completion-quality2-baseline --output-dir tests/results/completion-quality2-final-performance
```

A failed intermediate multi-file probe used identical file contents, which the
existing uploader correctly deduplicated to one ID. The fixture was corrected
to use distinct contents and assert distinct IDs. The passing final test checks
actual multi-file isolation; production deduplication and assertions were not
weakened. All diagnostic and failed reports are retained.

## Measured quality and performance

Final measurements will be recorded here when their runs finish. The known
40-case retrieval cohort, table questions, book and drawing samples have already
been exposed; they are development/regression evidence. No new independent
holdout or human score is claimed.

The immediate predecessor used for matched benchmarks is an isolated
reconstruction verified against **all 157 entry hashes**. The
[reconstruction script](tests/results/completion-quality2-reconstruct-baseline.py)
fails rather than creating a baseline if any byte hash differs. This is a
verified reconstruction, not a claim that a checkout copy was made before edits.
No live database was copied.

Performance jobs wait until regression, browser and live jobs finish. The
standard two-summary benchmark checks for regressions in existing paths.
[An additional QA benchmark](tests/results/completion-quality2-benchmark-qa.py)
compares the two changed exposed questions with real, untimed fixture ingestion.
Cold means the answering model was unloaded from residency; OS caches are
uncontrolled. Warm residency is explicitly established when the baseline's
zero-call answer left the model unloaded. Residency setup is outside the timer.
Each baseline/candidate/cache combination retains its answer, trace, model
calls, available token counts, first validated server delta, verification and
retrieval timers, errors and process lifetime memory peak.

Two cases per cache state are insufficient for p95 or general speedup claims.
First validated server output is not browser display acknowledgment. Python
process lifetime peak includes setup; Ollama resident allocation is not a
sampled GPU or whole-system peak. The orchestrator's small Windows venv-launcher
memory samples are not application-memory measurements.

## Acceptance and remaining work

| Workstream | Status | Scope |
|---|---|---|
| Engineering regressions | Pending final run | Twelve new preflight tests and all browser suites pass |
| Baseline and frozen constraints | Passed | Entry/candidate hashes and unchanged live state |
| Narrow abstention and entity relevance | Pending final run | Reproduced failures fixed in development and targeted live probes |
| Bounded QA acquisition | Pending final run | Supported paraphrase now answers; isolation and over-budget controls pass |
| Tables, summaries and native drawing regression | Pending final run | Existing checks retained; no new capability inferred |
| Automated general answer-quality qualification | **Not Qualified** | No fresh independent holdout; broader semantic and usability limits remain |
| Experimental planner promotion | **Not Qualified** | Production routing remains in use; existing gates unchanged |
| Offline review infrastructure | Pending final regression | Existing synthetic security/browser checks retained; no real enrollment performed |
| Matched performance | Pending measurement | Scheduled after competing workloads |
| General human acceptance | **Pending** | Genuine eligible reviewers and submissions unavailable |
| Real P&ID human acceptance | **Pending** | Independent qualified original-sheet annotations and reconciliation unavailable |
| Release-owner approval | **Pending** | No owner approval supplied or fabricated |
| Remote/network review | **Not Implemented** | Intentionally offline |

The code recognizes a bounded set of unavailable-detail phrasings and explicit
relationships; it is not a general semantic verifier. Questions without even a
topic connection, large documents, and ambiguous multi-file scope can still
abstain. Some valid paraphrases, teaching analogies and requested explanation
formats remain unqualified with semantic review off. Real P&ID detection,
classification, topology and verified-value metrics still require the genuine
independent corpus and experts described in the frozen protocol.

The unchanged legacy API `label: "Exact"` compatibility caveat and the skipped
privilege-dependent file-symlink probe remain documented in the previous report.
Current UI/chat use the separate assurance fields; the offline ledger does not
promote local counts. No human identities, ground truth, scores or approvals
have been manufactured.
