# Drawing metadata request: Windows worker and five-field extraction

The exact reported question now completes for the three selected PDFs through an isolated chat running the Windows Selector event loop. The response is built from native PDF title-block evidence, with no answering-model call. This fixes the reproduced application failure; it does not establish independent engineering acceptance.

## Reproduction and root causes

- Ollama responded to both model discovery and a bounded llama3.2:3b generation check. The reported error also reproduced without any answering-model call.
- Windows Selector loops cannot run `asyncio.create_subprocess_exec`. Native drawing analysis raised `NotImplementedError`, which the generic chat error handler rendered as “The reply failed. Check Ollama, then retry this response.” The exact message was reproduced with all three PDFs in isolated fixtures.
- PROJECT NO was missing as a distinct native field and was interpreted as project title. It now has its own requested field and ruled-column extraction.
- Explicit “all these PDFs” now uses the selected PDF set rather than inheriting an earlier single-drawing scope. Label punctuation is excluded from project-name values.

## Implementation and frozen boundaries

Changed source files relative to the metadata-fix entry snapshot:

- `RAG/drawing_chat.py`
- `RAG/drawing_extract.py`
- `RAG/drawings.py`
- `tests/check_drawing_metadata.py`

The worker uses ordinary subprocess pipes and moves blocking communication to a thread. The OS resource boundary is installed before input is sent. Cancellation kills the child and drains its pipes before releasing the single worker slot, including repeated cancellation. Startup failures also kill/reap the child. Existing 30-second wall, 25-second CPU, 512 MiB memory, one-process, 64 KiB request and 8 MiB result limits remain unchanged.

Native analysis is versioned as drawing-native-v4 so older cached analyses cannot silently omit project numbers. Existing evidence remains source/revision bound. Missing or conflicting fields stay unresolved; project numbers are not inferred from filenames or nearby drawing references.

The live database contains 3 uploaded files at read-only inspection and remains SQLite PRE_ACTIVATION. Its bytes changed during verification: the application completed a retry of this request (message 56) and stored three ready native-v4 analyses. The read-only observation confirms all five values for each PDF and zero answering-model calls. This workflow did not create/retry that live message; tests used isolated databases. No storage migration or deployment change was made. llama3.2:3b, the embedding model, review mode and all frozen operating limits are unchanged.

The regression wrapper correctly recorded database_unchanged=false. That guard and the first failed closeout attempt are retained; the passing focused/full child tests do not erase it. Byte-for-byte live-database stability across this run is Not Met due to application activity. Final reconciliation separately verifies unchanged source/configuration and PRE_ACTIVATION state; no live data was restored or overwritten to obtain a passing hash.

## Actual verification

| Run | Passed | Failed | Errors | Skipped |
|---|---:|---:|---:|---:|
| Before: three reproductions | 0 | 2 | 1 | 0 |
| Expanded targeted checks | 10 | 0 | 0 | 0 |
| Final focused | 214 | 0 | 0 | 0 |
| Final full regression | 399 | 0 | 0 | 0 |
| Browser suites | 6 | 0 | 0 | 0 |

Counts overlap; they are not additive unique tests. The final suites include the final project-label punctuation change. Tests cover the exact three-PDF request on a Selector loop, per-file source evidence, saved/released equality, separate project numbers, missing/conflicting fields, explicit all-file scope, mixed metadata/dimension requests, repeated cancellation, timeout, failed OS limits, and oversized worker input.

Final focused duration: 507.049 seconds. Final full duration: 1591.856 seconds. The isolated exact-request probe took 14.86 seconds after ingestion, with zero answering-model calls. This single development observation is not a p95 or a speedup claim; uploads used fixture embeddings and real native PDF analysis.

The initial native-worker inspection encountered the sandbox’s Windows pipe PermissionError; permission-enabled runs used isolated test directories. That environment failure is distinct from the reproduced Selector-loop NotImplementedError. Existing test expectations and thresholds were not weakened.

Commands (from Stage 9; use fresh result paths for another run):

```powershell
& '..\.venv\Scripts\python.exe' -B tests/run_regression.py --pattern check_drawing_metadata.py --output tests/results/drawing-metadata-after-v2.json
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase regression --output-dir tests/results/drawing-metadata-final-regression
& '..\.venv\Scripts\python.exe' -B tests/verify_completion.py --phase browser --output-dir tests/results/drawing-metadata-final-browser
& '..\.venv\Scripts\python.exe' -B tests/results/drawing-metadata-probe.py
```

## Captured corrected response

```text
Project title: **VINYLS PROGRAM CHLOR ALKALI \(1035 KTA CHLORINE\)**.

Drawing title: **PIPING AND INSTRUMENTATION DIAGRAM PRIMARY BRINE PURIFICATION \(SODA ASH PREPARATION\)**.

Project number: **GP3201**.

Drawing number: **GP3201-G41-PA081-000007**.

Revision: **04**.

Source: page\_13.pdf · PDF page 1. Open the drawing evidence to inspect the original region.

Project title: **VINYLS PROGRAM CHLOR ALKALI \(1035 KTA CHLORINE\)**.

Drawing title: **PIPING AND INSTRUMENTATION DIAGRAM PRIMARY BRINE PURIFICATION \(REACTOR, RETENTION & FLOCCULANT TANK\)**.

Project number: **GP3201**.

Drawing number: **GP3201-G41-PA081-000008**.

Revision: **04**.

Source: page\_14.pdf · PDF page 1. Open the drawing evidence to inspect the original region.

Project title: **VINYLS PROGRAM CHLOR ALKALI \(1035 KTA CHLORINE\)**.

Drawing title: **PIPING AND INSTRUMENTATION DIAGRAM PRIMARY BRINE PURIFICATION \(REACTOR & RETENTION TANK\)**.

Project number: **GP3201**.

Drawing number: **GP3201-G41-PA081-000009**.

Revision: **02**.

Source: page\_15.pdf · PDF page 1. Open the drawing evidence to inspect the original region.
```

## Separate acceptance status

| Workstream | Status |
|---|---|
| Exact five-field, three-PDF request | Passed on the selected development PDFs |
| Worker compatibility and safety checks | Passed |
| Final engineering regression and browsers | Passed |
| Live database hash stability across verification | Not Met: successful application retry recorded; warning retained |
| Deployment, model limits and storage activation | Unchanged |
| Existing general answer-quality and teaching qualification | Not Qualified; earlier unresolved cases remain |
| Experimental planner promotion | Not Qualified; production routing retained |
| Offline review tooling | Engineering regression passed; no new human submissions |
| Independent general human acceptance | Pending |
| Independent real P&ID acceptance | Pending |
| Release-owner approval | Pending |

Remaining limitations: this request inspects the first PDF page by default and reports that page explicitly; an explicit page request is supported. Unreadable/raster-only or unstructured title blocks remain unresolved. This task does not fix the previously reported humidity-comparison false refusal, two abstention proxy misses, or establish broad summary/teaching quality. Their earlier measurements remain historical evidence, not a fresh general-quality run on this snapshot.

See [the earlier quality report](STAGE9_FOLLOWUP_RECOVERY_REPORT.md) for those outstanding limitations. No reviewer identities, human scores, real ground truth or release approval were fabricated.

Evidence: [before](tests/results/drawing-metadata-before.json), [exact isolated response](tests/results/drawing-metadata-response.json), [successful live retry observation](tests/results/drawing-metadata-live-observation.json), [candidate](tests/results/drawing-metadata-candidate.json), [final manifest](tests/results/drawing-metadata-final-manifest.json), and [validation/change hashes](tests/results/drawing-metadata-validation.json).
