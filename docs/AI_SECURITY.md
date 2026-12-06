# AI security and repair contract

## Trust boundary

Deterministic observations, fingerprints, evidence, exceptions, and policy are authoritative. Model text is data. It cannot issue a verdict, execute a shell command, rewrite an observation, or approve its own patch.

Prompts contain purpose-built packets with at most 20 prioritized observations and a default 60,000-character budget. Repository text is explicitly marked untrusted. Output citations must name existing observation and attempt IDs. Unknown fields and oversized arrays or strings are rejected. One correction request contains validation errors and no new repository context.

## Redaction

Redaction runs before prompt construction and again before transmission. Rules cover private keys, authorization values, provider tokens, secret assignments, cookies, and common connection strings. Reports contain rule IDs and counts only. No regex filter guarantees discovery of every secret; do not send sensitive repositories to external providers.

Raw prompt source is not stored by default. Provenance stores a redacted digest, provider, model, schema and prompt versions, request ID, token counts when returned, and timestamps. AI artifacts link to a run and evidence digest but are excluded from that evidence digest.

## Patch scope

Unified diffs are required. Forbidden by default: configuration, policy, evidence, CI workflows, signing material, binary patches, absolute paths, parent traversal, symlink escapes, files outside the repository, and test edits. Tests need explicit `--allow-test-edits`. Patch size and target size are bounded. Application uses `git apply --check`, atomic rollback on failure, human approval, and clean current re-verification. No auto-commit or auto-push occurs.

`INFRA` requires environment investigation. `UNKNOWN` requires missing evidence. `PRE_EXISTING` is not selected for mandatory repair. `FLAKY` attempts remain recorded.

## Regression-test proof

Approved candidates execute in isolated base and current snapshots. `BASE_FAIL_CURRENT_PASS` is meaningful fix evidence. `NOT_FIX_PROOF` covers base PASS/current PASS. Base NOT_APPLICABLE and all other results remain explicit. Existing assertions are never rewritten by the workflow.

## Team server

The optional self-hosted API verifies EdDSA or RS256 OIDC JWT signatures, issuer, audience, expiry, and subject. Middleware enforces viewer, developer, approver, policy admin, and system admin role levels. This is not a hosted multi-tenant SaaS, SAML, SCIM, compliance certification, or corporate identity for local SQLite labels.
