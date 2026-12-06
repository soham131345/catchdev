# ADR-001: One deterministic differential engine

## Status

Accepted for v0.2.0.

## Context

CatchDev v0.1 selected affected pytest tests and reran current failures at a baseline. Test selection and dependency heuristics are crowded categories, while teams need a consistent answer across tests, lint, security, contracts, migrations, builds, and arbitrary checks. A green exit without explicit observations, a valid base, or comparable environments is unsafe.

## Decision

Keep one Python CLI engine and add adapters, never independent language-specific cores. Run base and current from isolated snapshots under explicit setup and environment contracts. Normalize process, JUnit, SARIF, and generic JSON observations into subject + status + fingerprint. Separate observation from policy. Preserve all attempts and raw-log digests. Default to full execution; AST selection is an optional, disclosed optimization with full-suite fallback.

PASS requires actual allowed observations. UNKNOWN, SKIPPED, and FLAKY do not silently pass. Missing base/setup/tools are never NEW. Current-only results carry no differential claim. Evidence is unsigned and explicitly labeled.

## Consequences

- Polyglot coverage grows through existing specialist tools rather than CatchDev reimplementing their rules.
- Double execution and environment setup add cost and configuration burden.
- Stable evidence and adapter schemas become compatibility surfaces.
- Local verification remains fully open-source; collaboration, identity, signing, retention, and organizational history can be separate integrations rather than restrictions on the core engine.
