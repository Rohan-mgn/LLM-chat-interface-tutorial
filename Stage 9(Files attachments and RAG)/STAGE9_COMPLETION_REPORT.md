# Stage 9 completion and acceptance report

This report implements the root `Stage_9_Revised_Completion_and_Human_Acceptance_Plan.md`.
It does not grant independent human acceptance or release approval.

## Candidate and decision boundaries

The final candidate is bound to **157 source, test, frontend, protocol, prompt,
dependency-specification and fixture hashes** in
[the final manifest](tests/results/completion-session-final-manifest.json).
The [session-entry manifest](tests/results/completion-session-venv-entry-manifest.json)
predates this continuation's changes. The earlier uncommitted implementation was
already present at entry; it is preserved and included in final verification.
Historical committed-baseline results and session-entry results are different
comparators and are identified below.

The live database was inspected read-only: **SQLite, PRE_ACTIVATION, zero live
files**. No migration, live conversation write, deployment configuration change,
model download or additional AI model call was performed. `llama3.2:3b` remains
the sole answering/reasoning model; `embeddinggemma:latest` remains the embedding
model. Another installed model's appearance in Ollama inventory is not evidence
of its use. Claim review stays **off**. The frozen limits remain two retrieval
rounds, four planner decisions, eight tools, one bounded repair, 16,384 context
tokens and one concurrent text-model request. Existing automated thresholds are
unchanged.

The final focused, full, browser, live-evaluation execution and matched benchmark
runs are complete. Engineering regressions passed. Automated general-answer
quality is Not Qualified, and human acceptance decisions remain Pending.
The [final reconciliation](tests/results/completion-session-final-validation.json)
checks every verification phase against the frozen candidate and
[the post-verification manifest](tests/results/completion-session-final-after-manifest.json),
including unchanged database, model digests, environment settings and dependencies.

## Separate workstream acceptance decisions

| Workstream | Status | Basis and boundary |
|---|---|---|
| Engineering regressions | **Passed** | Final focused 139/139, full 363/363, all six browser suites; zero regression failures/errors/skips; unchanged snapshot |
| Baseline, manifests and frozen constraints | Passed | Entry/final hashes and read-only PRE_ACTIVATION checks; historical results kept distinct |
| Deterministic evidence and guarded release | Passed within tested scope | Final focused adversarial checks include changed identifiers, forged citations, expiry, partial support, revisions and final output |
| General answer-quality qualification | **Not Qualified** | No fresh independent holdout; paraphrase, teaching and abstention deficiencies remain |
| Production routing and experimental planner | **Not Qualified** for planner promotion | Production route retained; both experimental modes fail unchanged qualification gates |
| Table intent and exact tools | Passed on exposed/development checks | 11/11 separate argument, result and selected-answer checks; independent quality still Pending |
| Full-document synthesis and teaching | **Not Qualified** | Cited section recovery works; general completeness, analogy and audience quality not established |
| Native P&ID development | Passed on limited development checks | 7/7 smoke cases and drawing regressions; no real-corpus precision/recall claim |
| Offline review infrastructure | Passed on synthetic engineering checks | Crypto, isolated viewer, immutable import/adjudication and gates tested; real enrollment remains external |
| Matched cold/warm performance | Passed as a measurement exercise | Eight serial baseline/candidate probes completed after other workloads; two cases per state, no p95 or general speedup claim |
| General human acceptance | **Pending** | No genuine eligible independent submissions |
| Real P&ID human acceptance | **Pending** | No qualified independent reconciled real-sheet ground truth or sign-offs |
| Release-owner approval | **Pending** | No genuine owner approval; neither human gate has passed |
| Remote/networked review | **Not Implemented** | Intentionally offline; no remote-session security claims |

“Passed” in a development or engineering row does not qualify its independent
human counterpart. Stage 9 is **not fully accepted**, and release approval has
not been granted.

## Implemented behavior and root causes

| User-visible defect | Root cause and change | Evidence |
|---|---|---|
| Supported authorship/date answers became long quotation dumps | Explicit relationships now produce direct cited facts; PDF tabs and hyphenated date requests normalize safely. Multiple requested documents and subquestions cannot be silently collapsed into one fact. | `RAG/evidence_contract.py:70`, `main.py`, closeout tests, book development run |
| A supported date answer falsely said that the same request was uncovered | Retrieval's lexical coverage heuristic was treated as final answer coverage. A verified single explicit field can reconcile that heuristic; the raw retrieval diagnostic is retained. | `RAG/claim_gate.py:272`, date closeout test |
| Correct extracted JSON containing a literal source marker was rejected | The citation scanner treated literal tool data as generated citations. Only unchanged application-produced direct tool JSON is exempted from prose scanning; provenance checks and forged-output rejection remain active. | `RAG/grounding.py`, exact-extract and forged-fence tests |
| Optional semantic approval could accept a changed equipment identifier | Identifier equality now independently constrains semantic approval; source-side critical values are also checked. The model cannot override these deterministic checks. | `RAG/claim_gate.py`, changed-identifier final-output test |
| One unsupported clause suppressed useful supported information | Claim-level decisions retain supported content. Comparison recovery reserves actual definitions of the requested subjects before generic mentions, within the existing character cap. | `RAG/claim_gate.py`, `RAG/evidence_contract.py:195`, quality/boundary/closeout suites |
| Full-document output lost source-linked sections | Existing completion changes preserve section coverage, substantive cited spans and supported procedure content. General semantic completeness, audience adaptation and analogy support remain limited. | `RAG/answering.py`, complete-context probes; limitations below |
| Arithmetic answered the wrong question | The retained completion implementation validates aggregation, grouping, filters, selectors, ordering and population against full bounded schema/value catalogs. Unique repairs share the existing repair allowance. Percentage points require explicit percentage representation. | `RAG/table_intent.py:101`, `RAG/table_schema.py`, `RAG/table_tools.py`, table suites |
| Validation could finish after the operation deadline and still release text | The original document deadline is checked after verification and before any answer delta. Preparation and verification durations are separately recorded. | `main.py:512`, expired-verification SSE/persistence test |
| A corrected adjudication could keep counting its superseded predecessor | Correction assignments immediately remove old primary/adjudicator decisions from acceptance eligibility while preserving immutable originals. | `review/store.py:214`, adjudication correction test |
| Invalid timestamps could bypass review timing rules | Expiry/submission timestamps must be finite numbers, not booleans, and fall after issuance and before expiry, with bounded future-clock tolerance. | `review/store.py`, temporal boundary tests |
| One self-declared local drawing review displayed “Exact” | New optional assurance fields distinguish local review from independent acceptance. UI/chat display “Locally reviewed”; old count reads gain presentation fields without rewriting stored records. | `RAG/drawing_symbols.py:9`, drawing routes/chat, `static/drawings.js:167`, annotation/browser checks |

The [final defect register](tests/results/completion-session-final-defect-register.json)
records severity, affected behavior, ownership, changed files and focused
evidence. Final closeout status must be read with the final test results and
limitations in this report.

**Compatibility limit:** the legacy count `label: "Exact"` is retained in the
stored/API shape. New clients must use `display_label`, `assurance_version`,
`independently_verified` and `independent_acceptance`. An older external client
ignoring these fields can still display the legacy label. The offline evaluation
ledger never automatically promotes a live application count.

## Measured before/after cohorts

All book, drawing, table, retrieval and summary cases below are development or
historically exposed material. None is a new independently curated holdout.
Keyword presence, resolving citations and completed requests are reported only
as the narrow checks they are.

| Cohort | Before | Final candidate |
|---|---|---|
| Exact extraction and claim-release reproduction, correct venv | 32/33 passed; literal `[SOURCE_…]` data triggered rejection | Relevant cases pass in final focused/full suites |
| New closeout reproductions before fixes | 3 failures among 6 tests: exact data, changed identifier, superseded adjudication | Expanded closeout suite included in final regression |
| Drawing assurance reproduction | 4/5 passed; local review lacked independent-assurance display | All five annotation cases pass, including new final-output assertions; drawing browser passes |
| Five table development questions, committed historical baseline | 0/5 result checks; Engineering used maximum 80 instead of total 100; four comparisons failed validation | 5/5 result checks |
| Six historically exposed table questions | Historical 3/6; not an untouched holdout | 6/6 result checks |
| Eleven table outputs, separate post-hoc audits | Not collected as a separate baseline metric | Arguments 11/11; arithmetic/safe-unavailable 11/11; selected answer statements 11/11; released text equals persisted text 11/11 |
| Five book questions, earlier completion baseline | 4/5 term/page checks despite quotation dumps; unsupported symbol request errored | 5/5 term/page/citation checks; direct author/date answers; unsupported symbol request explicitly unverified |
| Seven drawing development questions | Historical development material, not real independent truth | 7/7 limited content/source checks; real detection precision/recall unmeasured |
| Two complete-context scenarios, direct and forced hierarchical paths | Preserved historical traces | 4/4 requests completed; no human usefulness or semantic-completeness score |
| Experimental planner, 20 first decisions per mode | Prior exposed run: structured valid 100%, selection/scope 55%; native valid 70%, selection/scope 55% | Final structured valid 100%, selection/scope 65%; native valid 75%, selection/scope 60%; both fail frozen qualification gates |

Table details are in
[the separate argument/answer audit](tests/results/completion-session-final-table-audit.json)
and its [reproducible audit script](tests/results/completion-session-table-audit.py).
This checks exact expected operations, filters, baseline/current selection,
numeric statements, ties and missing/zero-data caveats. It is implementation
authored, post-hoc and narrow; it is not a human faithfulness score or a new
qualification threshold.

The historical table baseline is
`completion-final-baseline/table-before.json`; its source snapshot is preserved
under `tests/.artifacts/completion-head-baseline/snapshot.json`. The book baseline
is `completion-book-before.json`. The session-entry full regression reproduction
is `completion-session-reproduce-venv.json`. A preliminary invocation with
global Python failed to import PIL; the actual verification uses the repository
venv and is not counted as that environment diagnostic.

### Useful changes and remaining poor answers

The book authorship baseline responded with “I couldn't verify the drafted
answer” followed by several long source blocks. The improved response is a
single direct sentence naming Michael Munn and David Pitman with a page-3 source.
The early-release question is answered by the explicit `First Release:
2022-07-20` field. These are narrow, source-established relationships, not
guesses based on names or dates occurring nearby.

The conceptual comparison now retains the definitions of local, global and
cohort explanations and the source's novel-data caveat. It still includes extra
source sentences and a conservative verification caveat. This is more useful
than the original quotation dump, but does not establish consistently natural
scientific synthesis.

The water-cycle and maintenance probes retain source-linked stages, procedure
conditions and practice material where supported. A requested analogy or
age-specific explanation can be removed when it cannot pass the available
deterministic checks. General paraphrase acceptance, directness, readability,
complete subquestion coverage and semantic entailment are **Not Qualified**.
Semantic review was not silently enabled to improve the scores.

The exposed retrieval evaluation also reveals unhelpful answers to questions
whose requested value is absent: related source sentences may be returned with
a generic verification caveat instead of a direct, narrow abstention. This is an
open quality defect. Some valid absence statements are missed by the existing
phrase-based abstention grader, so its score must not be interpreted as a
human-confirmed error rate.

The final 40-case retrieval run measured hit/recall/MRR/NDCG **0.90 on 20
applicable cases**, correct routes **40/40**, correct tools **10/10**, expected
answer-term presence **29/30**, resolving citations **28/28**, and the unchanged
abstention phrase check **4/10**. The two paraphrase cases scored **1/2** for
answer-term presence. These denominators differ deliberately; inapplicable
cases are not counted as successes.

Concrete remaining failures: `aquarium_policy-2` unnecessarily returned no
evidence; `expedition_notes-4` returned the cable-car fact when asked for ridge
elevation; `long_chronicle-3` and `poisoned_catalog-4` returned nearby facts
instead of answering the missing-value request; `cargo_registry-4` did not
resolve an ambiguous follow-up. Two phrase-grader failures have useful absence
content (`poisoned_catalog-2`: no credentials listed; `cargo_registry-2`: H-503
has no recorded assignee). They are not silently rescored as passes. Full
per-category results and answers remain in
[the final exposed retrieval report](tests/results/completion-session-final-live/retrieval-historical.json).
Small categories of one to three cases cannot establish general quality.

## Offline independent-review handoff

The implementation includes owner-operated export/import commands and a
standalone offline reviewer, with no new review service or production endpoints.
Use [the complete operating instructions](review/README.md) and
[the frozen protocol](review/protocol-v1.json).

The installed `cryptography` dependency is verified in the manifest. Packages
use Ed25519 signatures and X25519/HKDF-SHA256/AES-256-GCM authenticated encryption,
separate signing/decryption keys and passphrase-encrypted private keys. There is
no plaintext fallback when crypto is unavailable. An explicitly decrypted
reviewer-local working file is a documented custody step.

The system enforces assigned-item/source/revision/candidate binding, approved
roles and keys, expiry and revocation, exact reimport idempotence, conflicting
submission rejection, immutable originals, signed corrections/withdrawals,
two-primary-review separation and third-party adjudication. Ground truth is
frozen before prediction measurement. Release approval requires a genuine
authorized owner statement and passing human gates.

The viewer provides complete assigned source material, whole-sheet PNG viewing,
original PDF download, keyboard coordinates and pointer annotation, anchored
scores and explicit completion attestations. PDF execution is not embedded;
original PDFs require an isolated reader with scripting disabled. Package text
is rendered as text, not trusted HTML. The standalone `file://` bootstrap was
checked separately; full synthetic workflows were browser-tested.

[The synthetic encrypted handoff](tests/results/completion-session-review-demo)
contains public test keys, an encrypted assignment and an explicitly decrypted
viewing example. Its discarded private keys, absent submissions and synthetic
eligibility mean it cannot be used for actual acceptance. No real reviewer
identity, qualification, score, ground truth or approval has been invented.
Actual reviewers must generate their own keys and undergo owner-verified
out-of-band enrollment.

The 120-question workbook is implementation-authored development scaffolding,
ten questions per category, **not** an independent holdout. Genuine curators must
approve or replace unexposed material and freeze the final dataset before
candidate exposure. Real P&ID acceptance additionally needs at least 20 eligible
original sheets, two qualified independent experts, a qualified adjudicator when
needed, reconciled annotations and the frozen per-class/type sample rules.

Security probes cover corrupted signatures/ciphertext, roles, assignments,
cross-file isolation, stale sources, expiry, revocation, replay, conflicting
duplicates, immutable submissions and concurrent ledger-head conflicts.
Additional probes rejected excessive nesting, oversized envelopes/assets,
archive headers without decompression, executable asset types and traversal.
A real Windows directory junction was rejected. A separate real file-symlink
probe could not run because the environment lacked the required privilege; it
is recorded as **skipped**, not passed. See
[additional security results](tests/results/completion-session-extra-security.json)
and [junction evidence](tests/results/completion-session-junction-security.json).
The tested security/store hashes match the final candidate.

Remote sessions/network-review security are **Not Implemented**, by design.
The offline chain is tamper-evident, not tamper-proof against a privileged owner.
Revocation cannot retract already decrypted offline material. Keys, confidential
transfer, protected receipts/backups and reviewer-device custody remain genuine
human operational responsibilities.

## Verification and performance

The final focused regression passed **139 tests**, with **zero failures, errors
or skips**, in **307.757 seconds**. The fresh full suite passed **363 tests**,
with **zero failures, errors or skips**, in **1,626.818 seconds**. All **six browser
suites** passed (desktop and mobile). All source and database hashes remained
unchanged during these runs. The full suite includes the unchanged
1,000-interleaving publication stress test; periodic faulthandler “Timeout”
stack dumps during that test were diagnostics, not failed test outcomes.

Commands are run from the Stage 9 directory:

```powershell
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase regression --output-dir tests/results/completion-session-final-regression
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase browser --output-dir tests/results/completion-session-final-browser
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase live --output-dir tests/results/completion-session-final-live
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase performance --output-dir tests/results/completion-session-final-performance
```

The regression command runs the modified-area suites first, then discovers the
complete `check_*.py` suite. Every phase records source hashes and the live
database hash before/after. Temporary fixtures are isolated. Windows sandbox
tempfile restrictions caused earlier diagnostic failures; the final runs use
the approved fixture/browser execution environment. Those failed/incomplete
attempts remain retained and are not counted as passes.

The history audit read and hashed 235 earlier JSON/log/text artifacts, retaining
failure details and log findings:
[history audit](tests/results/completion-session-history-audit.json).
Ordering is filesystem modification time and is not asserted to be perfect
execution chronology. Historical 288-test/48-runtime-hash results and historical
LanceDB cutover reports do not qualify this candidate or describe current state.

The final performance comparison uses the preserved committed baseline and the
candidate with the same two exposed complete-document fixtures and direct
strategy. “Cold” means llama3.2:3b was explicitly unloaded from residency;
filesystem/OS caches were not flushed. “Warm” is an immediate repeat.
Ingestion is deterministic fixture setup outside the measured answer operation.
The benchmark records the actual Python process lifetime peak and Ollama
resident sizes; these are not GPU or whole-system peak-memory measurements.
Only two cases per cache state are available, so no p95 or general percentage
speedup claim is appropriate.

| Fixture/state | Baseline total / first release (s) | Candidate total / first release (s) | Candidate preparation / verification (ms) |
|---|---:|---:|---:|
| Water cycle, cold | 10.843 / 9.671 | 6.139 / 5.450 | 9.97 / 12.91 |
| Water cycle, warm | 4.092 / 3.269 | 4.013 / 3.257 | 6.34 / 10.71 |
| Maintenance, cold | 6.406 / 5.563 | 6.071 / 5.449 | 6.53 / 12.34 |
| Maintenance, warm | 4.068 / 3.463 | 4.227 / 3.520 | 5.78 / 12.10 |

All eight probes completed without an error, using one generation call each.
Candidate traces record zero repair attempts; the baseline did not separately
record that counter. Candidate reported prompt/output tokens were 949/235 for
water-cycle runs and 947/242 for maintenance runs. Baseline prompt tokens were
909 and 907 respectively, with 235–251 output tokens. The implemented prompt
and validation differences are part of the candidate comparison.

Python process lifetime peaks were 85.34–89.25 MiB for baseline and
85.07–88.55 MiB for candidate. Ollama reported 4,075,164,794 resident bytes for
llama3.2:3b in each observation, including that amount in `size_vram`; this is
resident allocation, not a sampled GPU peak. Baseline preparation/verification
timers were unavailable. Complete-context preparation includes scope and
evidence assembly; a separate retrieval-only timer is unavailable for these
paths. The broader exposed retrieval run separately recorded a 26.88 ms median
retrieval time, but overlapped offline tests and is not a controlled performance
comparison.

The benchmark ran serially after the other verification workloads completed.
Fixture document hashes match across baseline/candidate and cold/warm rows.
Time to first release is the server's first validated delta, not a browser
acknowledgment. Baseline summary answers were quotation dumps; the candidate
returned cited sections, with the teaching/analogy limitations described above.
The warm maintenance case was slightly slower. These observations do not
justify a general speedup claim. See
[baseline measurements](tests/results/completion-session-final-performance/baseline.json)
and [candidate measurements](tests/results/completion-session-final-performance/candidate.json).

The verification orchestrator's approximately 4 MiB process-memory samples
refer to the Windows venv launcher, excluding children; they must not be used as
application/model peak-memory measurements. The dedicated benchmark's
in-process measurements have the narrower scope stated above.

## Exact file scope

[Session-specific source changes](tests/results/completion-session-final-source-changes.json)
lists each of the 17 changed/added hashed files with before/after SHA256:

```text
RAG/claim_gate.py
RAG/drawing_chat.py
RAG/drawing_routes.py
RAG/drawing_symbols.py
RAG/drawings.py
RAG/evidence_contract.py
RAG/grounding.py
main.py
review/README.md
review/store.py
static/drawings.js
tests/benchmark_completion.py
tests/check_completion_closeout.py
tests/check_drawing_annotations.py
tests/completion_manifest.py
tests/run_regression.py
tests/verify_completion.py
```

This report and `IMPLEMENTATION_STATUS.md` are additional documentation changes.
The [complete working-tree file inventory](tests/results/completion-session-working-tree-files.json)
distinguishes the broader retained completion implementation from this
continuation's changes. The user-supplied root specification is inventoried, not
claimed as assistant-authored. Generated manifests, raw logs/results, synthetic
handoff materials and audit scripts are under `tests/results/completion-*`.
Unrelated cache files are not implementation deliverables.

Raw local traces retain full questions, answers, source passages, tool arguments,
validation decisions and released/persisted output where the harness supports
them. They can contain personal filesystem paths and document excerpts; this
summary deliberately uses relative paths and should be shared instead of
publishing those raw traces without owner review.
