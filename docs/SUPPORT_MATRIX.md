# Support matrix and limitations

## v0.2 support targets

| Area | Supported | Notes |
|---|---|---|
| Python | 3.9–3.13 | `tomli` is installed below 3.11. |
| Local OS | Linux, macOS | CI tests both. Windows legacy compatibility remains, but v0.2 process-group behavior is beta on Windows. |
| Git | Current Git with worktree support | Full base history or an accessible merge-base is required. |
| Execution | Local subprocess, GitHub Actions | No hosted execution service. |
| Checks | Arbitrary shell commands | Commands run with the caller's permissions. |
| Tests | JUnit XML | Pytest and any other runner producing JUnit. |
| Static/security/contracts | SARIF 2.1.0 or generic JSON | Specialist semantics remain with the specialist tool. |
| Output | Terminal, Markdown, JSON, raw logs | JSON is unsigned evidence. |
| Policy | Allowlist, bound expiring exceptions, offline replay | Identity verification/SSO is external. |

## Capability language

- **Runs:** CatchDev invokes a command, captures output, and applies timeout/exit policy.
- **Parses:** an adapter converts structured output to common observations.
- **Compares:** stable subjects and failure/finding fingerprints support base/current classification.

A generic process command that only runs is useful, but does not gain case-level analysis merely because it executed.

## Deliberate non-goals

CatchDev does not generate tests, remediate code, use an LLM as a judge, replace human review, replace CI, implement SAST/OpenAPI/migration rules itself, provide cloud history, or guarantee bug-free code. It does not eliminate flaky tests; it preserves same-revision attempt evidence.

## Deferred product areas

Hosted dashboards, shared history, SSO/SAML, RBAC, audit retention services, private control-plane deployment, policy signing, in-toto/DSSE export, mutation orchestration, benchmark statistics, broad language autodetection, and automatic remediation are not part of v0.2. Their absence is explicit, not mocked in the CLI.

## Known limits

- Base/current double execution costs time and may contend for services. Run benchmarks serially and use dedicated fixtures.
- Environment comparability only covers declared runtimes, lockfiles, variables, and health probes. Hidden state can remain.
- Normalization intentionally balances stability and sensitivity. Inspect raw logs when a fingerprint classification is disputed.
- Generic shell commands are trusted configuration. CatchDev is not a sandbox for hostile repositories.
- Quick AST selection can miss dynamic behavior. Full differential CI remains the authoritative mode.
- PyPI existence/age/download heuristics are advisory and only cover newly detected Python dependencies.
- Evidence digests do not authenticate a producer. Use an external signing/admission system when required.


## v0.3 status

| Capability | Label | Support boundary |
|---|---|---|
| Existing deterministic verification and replay | Stable compatibility | Existing v0.2 tests pass with AI disabled |
| Agent, Gemini, Ollama, Anthropic, OpenAI-compatible AI | Preview | Mocked tests; live status recorded in BENCHMARKS.md |
| Init, explain, repair, test, review | Preview | Advisory only; bounded and approval-based |
| SQLite history, policy, exceptions, retention | Beta | Single team runner, not hosted SaaS |
| Ed25519 signatures and offline gate | Beta | Authentication of bytes, not producer trust |
| Optional team API | Beta self-hosted foundation | OIDC JWT and role middleware; no SAML/SCIM claim |
| DSSE/in-toto export | Beta compatibility | Generic tested shape, no vendor integration claim |
