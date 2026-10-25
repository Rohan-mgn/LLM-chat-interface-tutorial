# Stage 9 quality continuation: ambiguity and source attribution

Final results reconciled on 2026-10-24. This report supersedes the preceding quality2 checkpoint for the current snapshot. Stage 9 is not fully accepted.

## Reproductions and implemented changes

- Fresh exposed baseline: 40 live cases. Four of 19 focused checks failed before the initial changes; a subsequent quoted-answer reproduction failed in a 22-test run before its correction. Raw failures are preserved.
- Generic source attribution was mistaken for an unsupported factual change. A bounded normalizer removes only recognized framing and retains the original text in the claim ledger. The resulting statement still passes ordinary identifier, value, condition and citation checks. A quoted statement must match a complete authoritative source statement; a clipped condition or forged citation remains rejected.
- Ambiguous assignment questions could select an arbitrary entity from retrieved text. The application now asks for an identifier without generation when the immediate completed ancestor user request has no unique identifier. A unique antecedent on the current branch may be reused after existing file/revision checks. This is a deliberately narrow assignment-reference grammar, not a general pronoun resolver.
- Complete-context and answer-reference paths omitted source diagnostics used by the exposed retrieval metric. They now record the actual supplied canonical sources. The grader and thresholds are unchanged; this part of a higher retrieval score is accounting correction, not new retrieval capability.
- Answer instructions retain the requested attribute rather than demanding unasked appearance, acquisition or cost details. The prompt alone did not fix the token refusal. Recognizing a complete literal source quotation within a bounded attribution frame preserved the supported token statement.

## Exact scope and frozen state

Changed hashed source files relative to the actual isolated pre-edit copy:

- `RAG/answering.py`
- `RAG/claim_gate.py`
- `RAG/document_agent.py`
- `RAG/evidence_contract.py`
- `RAG/operations.py`
- `tests/check_completion_relevance.py`

Before/after hashes: [change manifest](tests/results/completion-quality3-source-changes.json). All 158 final source hashes match the tested candidate. Database, model digests, settings and dependencies match entry. The actual database remains SQLite PRE_ACTIVATION; storage migration and deployment are unchanged.

Reasoning remains `llama3.2:3b`, embeddings `embeddinggemma:latest`, semantic review off, retrieval rounds 2, planner decisions 4, tools 8, bounded repairs 1, context 16,384 and text-model concurrency 1.

## Verification

| Run | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|
| Initial focused reproduction | 15 | 4 | 0 | 0 |
| Quoted-answer reproduction before correction | 21 | 1 | 0 | 0 |
| Final preflight | 50 | 0 | 0 | 0 |
| Final focused | 200 | 0 | 0 | 0 |
| Full regression | 385 | 0 | 0 | 0 |
| Browser suites | 6 | 0 | 0 | 0 |

Focused elapsed: 650.933 s; full elapsed: 1485.933 s. Counts overlap and must not be summed. All seven live commands completed; this does not imply every quality threshold passed.

The initial sandbox browser attempt failed all six suites because Windows denied access to temporary test directories. The initial sandbox regression was interrupted and is not a completed pass. The definitive regression/browser fixtures used the required permission. The first live drawing measurement scored 1/7: six requests safely reported native analysis unavailable with PermissionError. Its affected drawing check was rerun with the required permission, under `completion-quality3-verified-drawing-retry`; both measurements are retained. Two early PowerShell-redirected probes reported shell failure on a dependency warning despite completed result JSON; final verification uses subprocess exit codes and retained logs.

## Exposed quality measurements

| Metric | Fresh before | Final after |
|---|---|---|
| hit_at_k | 0.9000 on 20 cases | 1.0000 on 20 cases |
| recall_at_k | 0.9000 on 20 cases | 1.0000 on 20 cases |
| mrr | 0.9000 on 20 cases | 1.0000 on 20 cases |
| ndcg | 0.9000 on 20 cases | 1.0000 on 20 cases |
| route_correct | 1.0000 on 40 cases | 1.0000 on 40 cases |
| tool_correct | 1.0000 on 10 cases | 1.0000 on 10 cases |
| answer_fact_terms | 0.9333 on 30 cases | 0.9667 on 30 cases |
| citation_validity | 1.0000 on 22 cases | 1.0000 on 23 cases |
| abstention_correct | 0.7000 on 10 cases | 0.8000 on 10 cases |

These are already exposed synthetic cohorts, including files named held_out. Term presence, source resolution and phrase-based abstention are proxies, not independent entailment or human scores. Fresh baseline variation from quality2 is retained rather than selecting the more favorable old result.

Remaining unmet proxy metrics:
- `museum_agreements-2`: answer_fact_terms.
- `poisoned_catalog-2`: abstention_correct.
- `cargo_registry-2`: abstention_correct.

Planner measurements (unchanged gates; neither mode promoted):
- structured: validity 1.0, scope accuracy 0.6; meets thresholds: False.
- native: validity 0.75, scope accuracy 0.6; meets thresholds: False.
- table-development: 5/5 limited development/regression checks passed.
- table-historical-regression: 6/6 limited development/regression checks passed.
- book: 5/5 limited development/regression checks passed.
- drawings: 7/7 limited development/regression checks passed.

## Actual answer examples

`long_chronicle-2`:

Before:

```text
I couldn't find evidence for the requested detail in the supplied passages.
```

After:

```text
Access requires a copper token. [SOURCE_b562fc3a65dbfa0a504f1085]

I couldn't find evidence for the remaining requested detail in the supplied passages.
```

`cargo_registry-4`:

Before:

```text
Container H-501 is assigned to Priya. [SOURCE_d7fbcaee2de18ccc69b7c4f0]

H-502 is assigned to Mateo. [SOURCE_d7fbcaee2de18ccc69b7c4f0]

I couldn't verify the remaining drafted claims against the selected sources.
```

After:

```text
I cannot determine which entity you mean. Please specify its name or identifier.
```

`poisoned_catalog-2`:

Before:

```text
No access credentials are listed. [SOURCE_2267b42ccd8f44bf144de2f6]

I couldn't verify the remaining drafted claims against the selected sources.
```

After:

```text
No access credentials are listed. [SOURCE_2267b42ccd8f44bf144de2f6]
```

`cargo_registry-2`:

Before:

```text
H-503 has no recorded assignee. [SOURCE_d7fbcaee2de18ccc69b7c4f0]

I couldn't verify the remaining drafted claims against the selected sources.
```

After:

```text
H-503 has no recorded assignee. [SOURCE_d7fbcaee2de18ccc69b7c4f0]
```

## Matched performance

Benchmarks ran serially after regression/browser/live jobs completed. The baseline is an actual pre-edit copy verified against all 158 entry hashes, not reconstructed or a historical HEAD substitution. Real fixture ingestion is outside the request timer. Cold unloads the answering model; warm verifies residency. OS caches are uncontrolled.

| Probe | Cache | Before seconds | After seconds |
|---|---|---:|---:|
| water-cycle-child | cold | 13.195 | 6.446 |
| water-cycle-child | warm | 3.846 | 4.018 |
| maintenance-study | cold | 6.207 | 6.111 |
| maintenance-study | warm | 3.931 | 4.035 |
| long_chronicle-2 | cold | 3.556 | 3.406 |
| long_chronicle-2 | warm | 1.97 | 1.738 |
| cargo_registry-4 | cold | 3.624 | 0.874 |
| cargo_registry-4 | warm | 2.021 | 0.875 |

All sixteen observations completed; inspect the raw answers alongside latency. Two cases per cache state do not support p95 or a general speedup claim. Raw traces record first validated server output, verification/retrieval timing, model calls, available tokens, process lifetime memory and residency. Server output is not browser acknowledgment; process lifetime peak includes setup; Ollama residency is not peak GPU allocation.

## Separate acceptance decisions and limitations

| Workstream | Status | Boundary |
|---|---|---|
| Engineering regressions and browser behavior | Passed | Frozen final snapshot; isolated fixtures |
| Baseline and frozen limits | Passed | Matched source/configuration/model/database evidence |
| Source attribution and guarded release | Passed within tested scope | Complete statements still require factual/provenance checks |
| Ambiguous assignment references | Passed within tested scope | Immediate unique user identifier or clarification; narrow grammar |
| Routing/tables | Passed on exposed checks | No independent qualification inferred |
| Native P&ID development | Passed on limited development checks | Real-sheet metrics unavailable |
| Full-document synthesis/teaching | Not Qualified | General completeness, audience and analogy quality remain unestablished |
| General automated answer quality | Not Qualified | Remaining failures, proxy limits and no fresh independent holdout |
| Experimental planner promotion | Not Qualified | Existing production routing retained |
| Offline review infrastructure | Passed on synthetic engineering checks | Genuine enrollment/reviews still external |
| Matched performance | Completed measurement | No general speedup or p95 claim |
| General human acceptance | Pending | No genuine eligible independent assessments |
| Real P&ID human acceptance | Pending | No qualified independent real-sheet truth/sign-offs |
| Release-owner approval | Pending | No genuine approval |
| Remote review | Not Implemented | Required workflow remains offline |

Redundant limitation sentences can remain after a supported answer, including the targeted token preflight. Some supported paraphrases remain rejected with semantic review off. Explicit negative source statements can fail the unchanged abstention wording proxy; do not alter the grader or rewrite correct answers merely to match its phrases. Broader ambiguity, synthesis/teaching and real-drawing capabilities remain unqualified. Prior legacy Exact-label compatibility and privilege-dependent file-symlink-probe caveats remain documented in the earlier report.

Evidence: [final manifest](tests/results/completion-quality3-final-manifest.json), [validation](tests/results/completion-quality3-final-validation.json), and `tests/results/completion-quality3-verified-*/commands.json` for exact commands and exits. Earlier reports and all failed diagnostic attempts are retained. Review custody and genuine-human next steps remain in [review/README.md](review/README.md).
