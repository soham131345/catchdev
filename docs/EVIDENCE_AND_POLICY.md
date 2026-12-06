# Evidence and policy

## Evidence boundary

`catch-evidence.json` is unsigned, versioned execution evidence. It contains:

- Schema ID/version, run ID, timestamp, CatchDev and adapter API versions.
- Repository name/remote, base ref, base/head commits, merge-base, dirty flag, changed paths, and working-tree digest.
- Exact commands, check modes/capabilities, setup and run attempts, start/end/duration, exit/signal/timeout, and parser errors.
- SHA-256 stdout/stderr digests, local artifact paths, copied report paths, and parsed observations.
- Environment fingerprints, final subject states, policy decision, and a whole-evidence content digest.

Raw logs stay under `.catchdev/logs/<run-id>/` by default. They can contain source, paths, data, or secrets. Evidence is not automatically uploaded by the CLI. Review and redact before sharing.

The content digest detects accidental edits. It does not authenticate a producer, prove the commands were truthful, prevent a determined attacker from recomputing it, or make false output true. It is not an in-toto attestation or signature.

## Observation versus policy

Adapters record facts. Policy decides which states are acceptable. The default allowlist is:

```toml
[policy]
allow = ["PASS", "PRE_EXISTING", "RESOLVED", "NOT_APPLICABLE"]
```

You may allow `SKIPPED` or `FLAKY`, but that is an explicit organizational decision. `NEW`, `CHANGED`, `INFRA`, and `UNKNOWN` normally block. There is no permanent force flag.

## Bound exceptions

States listed in `exception_states` return exit `4` unless a valid exception applies:

```toml
[policy]
allow = ["PASS", "PRE_EXISTING", "RESOLVED", "NOT_APPLICABLE"]
exception_states = ["NEW", "CHANGED"]

[[policy.exceptions]]
check = "unit"
subject = "suite.known_issue"
fingerprint = "fnv0:exact-digest"
revision = "exact-head-commit-or-tree-digest"
reason = "INC-123 approved acceptance"
approver = "owner@example.com"
expires = "2027-01-31"
```

`check`, `subject`, `fingerprint`, and `revision` support shell-style globs. `revision` matches the exact head commit, current working-tree digest, or `current`. `reason`, `approver`, and ISO `expires` are mandatory. Expired or malformed exceptions do not apply. The applied exception and approver are copied into evidence.

Use exact fingerprints and revisions for high-assurance gates. Broad wildcards are convenient but weak. CatchDev does not verify the approver's identity; organizational SSO/RBAC belongs to an external enforcement layer.

## Exit precedence

1. `2 / ERROR`: any unexcused INFRA state.
2. `3 / UNKNOWN`: any unexcused UNKNOWN, SKIPPED, or FLAKY state.
3. `4 / EXCEPTION_REQUIRED`: an unexcused state listed in `exception_states`.
4. `1 / FAIL`: any other unallowed state.
5. `0 / PASS`: all states allowed or covered by valid exceptions.

## Validate and explain

```bash
catch validate catch-evidence.json
catch explain catch-evidence.json
```

Validation uses `src/catchdev/schemas/evidence-v0.json` and verifies the whole-content digest. `--skip-digest` is available for schema-only inspection, not enforcement.

## Offline replay

```bash
catch replay catch-evidence.json
catch replay catch-evidence.json --policy replacement.toml
```

Replay reconstructs recorded states and evaluates policy without running commands. With no replacement policy it uses the original allowlist, exception states, and exception rules. A replacement file needs a `[policy]` table; check tables are not required.

Replay proves that a policy produces a decision from recorded observations. It does not reverify tool output or repository contents.

## JSON compatibility

Schema and adapter API versions are independent of the package version. Consumers should reject unknown major schema versions and preserve unknown fields for forward-compatible tooling. The schema ships inside the Python wheel, so validation works offline after installation.
