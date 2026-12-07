# Changelog

## 0.3.1 Preview ? 2026-12-07

### Fixed

- Fixed annotation evaluation during imports on Python 3.9.
- Added standard-library discovery compatible with Python 3.9.
- Made the replay-policy command name consistent across supported Click versions.
- Pinned Ubuntu CI to 24.04 so Python 3.9 remains available.

### Validation

- All 115 tests passed locally under Python 3.9 and Python 3.12.
- The complete GitHub CI matrix passed across Python 3.9, 3.12, and 3.13 on Ubuntu and macOS.
- This remains a Preview release. External-trial Beta acceptance is still incomplete.

## 0.3.0 release candidate

### Added

- Provider-neutral advisory AI contracts, strict schemas, bounded redacted context, citation validation, and separate provenance artifacts.
- Agent request packages, Gemini, local Ollama, Anthropic, and OpenAI-compatible adapters with common failures and external-call consent.
- Bounded repair proposals, scoped unified diffs, approval, rollback, fresh verification, regression-test proof labels, and namespaced advisory review.
- Transactional SQLite history, migrations, queries, comparisons, recurrent fingerprints, UNKNOWN analysis, and retention.
- Versioned policy bundles, protected CI resolution, exception approval/revocation/expiry/audit, Ed25519 detached signatures, offline gates, and generic DSSE/in-toto export.
- Optional self-hosted OIDC team API with verified tokens and role middleware. No hosted multi-tenant SaaS claim.
- Action AI/history/signature/policy inputs, expanded agent skill, public benchmark, migration guide, zero-cost demos, and adversarial tests.

### Validation boundary

Live Gemini/Ollama recordings, premium live calls, publication, and five external release-candidate trials are not fabricated. Their status is explicit in the acceptance document.


## 0.2.0 — 2026-12-06

CatchDev moves from an affected-pytest helper to a deterministic differential verification runner.

### Added

- `catch verify` with isolated base/current snapshots, including uncommitted work.
- Strict `.catchdev.toml` v1 with setup, dependencies, tool/service/environment fingerprints, path scopes, ordering, timeouts, and retries.
- Process, generic JSON, JUnit, and SARIF adapters with capability declarations and stable failure fingerprints.
- PASS, NEW, PRE_EXISTING, CHANGED, RESOLVED, FLAKY, INFRA, SKIPPED, NOT_APPLICABLE, and UNKNOWN outcomes.
- Versioned unsigned evidence JSON, bundled JSON Schema, content digest, raw-log/report artifacts, terminal and Markdown reports.
- `catch list-checks`, `catch validate`, `catch explain`, `catch replay`, and `catch init`.
- Policy allowlists, bound expiring exceptions, exception-required exit, and offline replay.
- GitHub Action artifacts, sticky PR comments, commit status, outputs, and fail-closed enforcement.
- Updated pre-commit/pre-push hooks and deterministic coding-agent skill.
- Optional quick AST selection with full-suite fallback and optional PyPI dependency plugin with INFRA network handling.
- Reproducible multi-check demo, Python/Node/polyglot examples, full guide, ADR, support matrix, security policy, and CI matrix.

### Fixed

- Empty/no-test and malformed/missing-result paths no longer exit successfully.
- Missing or unusable baselines no longer create NEW attribution.
- Same test ID with a changed failure fingerprint is CHANGED rather than inherited.
- Nonzero empty/pass reports and missing commands cannot become PASS.
- Retry history is preserved and green retries become FLAKY.
- Unconfirmed environment mismatches prevent code-level attribution.

### Security

CatchDev v0.1 must not be used as a trustworthy enforcement gate. v0.2 evidence is unsigned and raw logs require review before sharing.

## 0.1.3 and earlier

Initial affected-pytest selection, baseline reruns, dependency heuristics, terminal/Markdown reports, hooks, Action, and agent skill.
