# Offline independent review

Human acceptance is **Pending**. No reviewers, qualifications, independent real-drawing truth, human scores, or release approvals have been created by the implementation. Synthetic fixtures are permanently ineligible for human acceptance.

The owner CLI and standalone browser tool have no network service. The tool reads only the assignment explicitly opened by the reviewer. The production application, database, deployment address, vector state, and model configuration are not used by this subsystem. Remote review sessions and their network/session security tests are **Not Implemented**.

## Trust and custody

Correction assignments supersede the previous primary or adjudicator decision
immediately. Acceptance stays Pending until the replacement is submitted and
reconciled; both signed originals remain in the audit ledger. Submission times
must be finite numeric timestamps between package issuance and expiry (with at
most five minutes of future clock tolerance).

Use the installed `cryptography` library (development environment: 50.0.2). Envelopes use Ed25519 signatures, an ephemeral X25519 key exchange, HKDF-SHA256, and AES-256-GCM. Encryption and signing keys are separate. Private keys are passphrase-encrypted PKCS8 files and are never included in assignments or submissions. If the library is unavailable, packaging fails closed; there is no plaintext export fallback.

Each actual human generates their own keys. The release owner verifies identity, independence from implementation/tuning/test development, qualifications, conflicts, and public-key fingerprint through an approved out-of-band channel. A signature proves possession of a registered key, not human independence or expertise. Both primary engineering reviewers and the adjudicator need demonstrated P&ID expertise. Do not use synthetic demo keys for real review.

Transfer only through owner-approved confidential channels. Revocation blocks later import/acceptance, but cannot recall previously decrypted material. Protect reviewer-local decrypted data and delete it according to your custody policy. Keep private keys outside production conversation storage and submitted packages. Preserve signed audit receipts in protected independent backups. The hash chain is tamper-evident; a privileged storage owner can still delete files or replace trust roots.

## Commands

Run from Stage 9 with `..\.venv\Scripts\python.exe -B review_cli.py`. Every write command asks locally for the operator's key passphrase; passphrases are not command-line arguments.

1. Each operator: `keygen --public public.json --key private.json`.
2. Owner: `init --store <separate-folder>/evaluation.sqlite3 --public owner-public.json --key owner-private.json`.
3. Owner: `enroll --input enrollment.json` with the same owner/store arguments. Enrollment contains `id`, `public`, `name`, `qualifications`, `independent`, `implementation_involved`, `test_development_involved`, `conflicts`, `owner_identity_checked`, `engineering_qualified`, `roles`, and `synthetic`. Use genuine declarations, not the example synthetic fixture.
4. Owner: `freeze --input evaluation.json`. See `Store.freeze` and the synthetic builder for the exact manifest shape. Freeze candidate/settings hashes, source hashes, questions and material hashes, applicability denominators, source scopes, supported classes and drawing types. Non-synthetic datasets require independent curator approval before candidate exposure.
5. Owner: `assign --input assignment.json`. Assignment fields are `id`, `evaluation_id`, `reviewer_id`, `item_ids`, `role`, `expires_at` (UTC epoch seconds), and `supersedes` (null for an original assignment). Roles are `answer`, `drawing`, or `adjudicator`; Exact attestation eligibility is separate.
6. Owner: `export --id assignment-id --input material-selection.json --evidence-root <approved-folder> --output assignment.enc.json`. Selection contains `materials` keyed by assigned item ID and `assets` entries containing `id`, relative `path`, and `media_type`. Exactly assigned source assets are permitted. Asset hashes must match the frozen manifest. Create multiple small assignments for larger datasets.
7. Reviewer: `open --public reviewer-public.json --key reviewer-private.json --peer owner-public.json --input assignment.enc.json --output reviewer-local.json`. This explicitly decrypts a local working copy. It does not open the production database.
8. Open the separately trusted `reviewer.html` locally. Select `reviewer-local.json`. Inspect the complete source documents, answer, citation targets, and rubric. Score every answer or annotate original sheets. Save each item and download local drafts before closing the tool. Completed submissions require an explicit human attestation.
9. Reviewer: `submit --public reviewer-public.json --key reviewer-private.json --peer owner-public.json --input review-submission.json --output signed-submission.enc.json`.
10. Owner: `import --id assignment-id --input signed-submission.enc.json` with owner/store arguments. The importer authenticates the reviewer and validates assignment, role, expiry/revocation, frozen hashes, schema, and scope.
11. Owner: assign an independent third adjudicator for material disagreements. The export includes both preserved primary submissions only after both finish. Primary reviewers never receive one another's answers. Adjudications are bound to the primary record hashes.
12. Drawing owner: `freeze-truth --id evaluation-id` only after reconciled exhaustive annotations; then `measure --id evaluation-id --input predictions.json`. Prediction data is never included in the primary drawing annotation package. Prediction schema is `candidate_hash` plus `items`, each containing `annotation`, `label`, and `verified_values`. The annotation uses the same scoped drawing schema; dimensions and verified connections must match reviewed evidence.
13. Owner: `status --id evaluation-id --public owner-public.json --store <folder>/evaluation.sqlite3`. `approve` additionally requires the private key, passing human gates, eligible genuine reviews, and an explicit locally entered release-owner statement. Automated test success cannot call this command on behalf of a human.
14. `audit --output receipt.json` exports signed immutable originals and chain receipts. `revoke-reviewer`, `revoke-assignment`, and `invalidate` require `--id` and `--input reason.json` containing a nonempty `reason`.

The CLI refuses to overwrite output files. If package output fails after issuance, create a new assignment and revoke the old one. Identical encrypted submission reimports are idempotent; conflicting submissions need an explicit correction assignment. Corrections preserve the originals. Ground-truth corrections after freeze require a new evaluation candidate.

Reviewers can withdraw a submission without rewriting it. Prepare a JSON record with `version: 1`, `kind: "withdrawal"`, `assignment_id`, `submission_hash` (SHA256 of the canonical encrypted original envelope), a nonempty `reason`, and `submitted_at` (UTC epoch). Use `sign-withdrawal` with the reviewer's own key and owner's public peer, then owner `import-withdrawal --id <assignment>`. A withdrawal remains possible after assignment expiry; revoked keys cannot sign new accepted records. The preserved submission stops counting toward acceptance. Corrections require a new assignment. Release approvals bind review record hashes as well as aggregate scores, so a correction with identical scores still requires new owner approval.

`development-curation-workbook.json` contains 120 implementation-authored prompts, ten per category. It is explicitly **Not Qualified** as an independent holdout. Drawing entries require independently supplied original sheets and expected annotations. Empty candidate answers, traces and human scores are intentional. Curators must approve or replace this development material and freeze a genuinely unexposed evaluation before a final candidate run. The synthetic package example in `tests/results/completion-review-demo` demonstrates encryption and viewing only; its keys are discarded and it has no human submissions or approval.

## Drawing annotations and original viewing

Current application responses add `assurance_version`, `display_label`,
`independently_verified`, and `independent_acceptance` to count evidence. A
single local review displays **Locally reviewed**, with independent acceptance
**Pending**. The legacy `label: "Exact"` is retained only for stored/API
compatibility; it is not independent qualification and new clients must use
`display_label`. Reading an old count adds this assurance without rewriting it.
The separate offline evaluation ledger does not promote live application counts.

Include original PDF sheets and approved whole-sheet PNG renders among the assigned assets. Rendering must use the existing bounded native drawing renderer; never execute document code or use a vision model. PNG previews use **one image pixel per canonical page coordinate unit**, matching the existing upright page convention. Freeze the original page, revision, region, class/profile and inclusion rules. Do not annotate a crop as if it were a whole sheet. Verify coordinate transforms against originals before final evaluation.

The viewer displays full-sheet PNGs and supports pointer rectangles and keyboard coordinate entry. Symbols, equipment associations, line types, junctions, connections, explicit dimensions/units/labels, unresolved items, and exhaustive attestations are editable as bounded structured data. Original PDFs are download-only, never embedded as executable HTML; use an isolated reader with scripting disabled. All document text and annotations are rendered as text, never trusted HTML.

The existing application drawing review remains a separate local attestation workflow. It does not become independently human-accepted because an internal checkbox is checked. This evaluation ledger never writes reviews into the live application database. Benchmark count agreement never authorizes an Exact result in the application. Acceptance-dataset Exact claims require exhaustive reconciled source/revision-bound annotations from both qualified reviewers and explicit scope attestation.

## Frozen protocol

`protocol-v1.json` records the added human gates without changing automated thresholds. Target 120 questions with at least ten per category; the twelve-category requirement makes 120 the effective minimum when all categories are included. Human thresholds are 90% usefulness (4/5+), 95% direct answers, 90% completeness, 85% usefulness per category, 95% appropriate abstention, at most 5% unnecessary refusal, and 100% material factual/citation support. Missing denominators remain Pending.

Drawing qualification requires at least 20 independently annotated eligible sheets, at least 30 truth instances per evaluated symbol class, and at least five sheets per evaluated drawing type. Freeze these strata before choosing/evaluating the final acceptance set. IoU matching is one-to-one at 0.5, with class-specific metrics and separate overall classification accuracy. Thresholds: 95% precision, 90% recall, 95% classification, 90% scoped page counts, 95% connection precision and recall, and 100% accuracy of verified engineering values. Undersampled strata remain Not Qualified. Confirmed safety violations fail the candidate regardless of mean scores.

## Limits and verification

Packages are signed JSON data, not archives. ZIPs, archive paths, symlinks in explicit input files, executable MIME types, duplicate JSON fields, nonfinite values, excessive nesting and oversized data are rejected. Limits: 64 MiB envelope input, 32 MiB plaintext, 64 assets, 16 MiB per asset and 24 MiB total assets. No arbitrary archive extraction is implemented, so ZIP bombs and traversal never reach an extractor.

Review privileges are enforced by assignment/key/role checks. This is an offline custody model, not a multi-user server or protection from a compromised reviewer device. Browser regression uses an isolated test-only origin; it does not add a production route. Browser behavior does not prove human competence or annotation correctness.

Synthetic tests cover encryption/signatures, assignment and source isolation, expiry, revocation, replay/conflicts, immutable records, adjudication, metric computation and UI rendering. Reports distinguish these engineering checks from independent human acceptance. No current dataset or automated score establishes either human gate.
