# Configuration reference

CatchDev reads `.catchdev.toml` by default. `catch verify --config path/to/file.toml` selects another file; a relative path is resolved inside `--repo`. Configuration version `1` is required.

## Run table

```toml
version = 1
[run]
base = "origin/main"
dependencies = "revision-deps"
install = "uv sync --frozen"
setup = "./scripts/prepare-services.sh"
env = ["DATABASE_URL", "API_TOKEN"]
lockfiles = ["uv.lock", "package-lock.json"]
quick = false
dependency_check = false
fail_on_suspicious = false
tool_versions = { python = "python --version", uv = "uv --version" }
```

- `base`: Git ref used to find the merge-base with `HEAD`. CLI `--base` wins.
- `dependencies`: `revision-deps` installs what each revision declares; lockfile differences make comparison `DECLARED_DIFFERENCES`. `same-deps` copies current declared lockfiles into the base before setup; a remaining mismatch is `UNCONFIRMED`.
- `install`: optional dependency-install shell command. It runs once per check per side before `setup`.
- `setup`: optional shared setup command, after `install` and before check setup.
- `env`: environment names to fingerprint. Evidence contains `unset` or a SHA-256 value hash, never the raw value. `--redact-logs` also removes these values from logs.
- `lockfiles`: exact repository-relative files used for fingerprints and `same-deps`. If omitted, standard Python, Node, Rust, Go, Ruby, PHP, and .NET lockfile names are detected.
- `quick`: enables the optional Python affected-test selector. CLI `--quick` wins.
- `dependency_check`: enables the optional PyPI plugin. CLI `--deps`/`--no-deps` wins.
- `fail_on_suspicious`: upgrades suspicious dependency observations to policy failures.
- `tool_versions`: name → shell probe. Output and exit code are fingerprinted; use non-mutating version commands.

## Check tables

Each `[checks.<id>]` creates one check. IDs may contain letters, digits, dots, underscores, and hyphens.

```toml
[checks.unit]
runner = "junit"
command = "pytest -q --junitxml=unit.xml {targets}"
report = "unit.xml"
mode = "differential"
timeout = 600
retries = 1
setup = "./scripts/test-setup.sh"
needs = ["contracts"]
paths = ["src/**", "tests/**", "pyproject.toml"]
env = ["TEST_DATABASE_URL"]
tool_versions = { pytest = "pytest --version" }
services = { postgres = "pg_isready -h localhost" }
```

| Field | Required | Behavior |
|---|---|---|
| `runner` | No; default `process` | `process`, `junit`, or `sarif`. |
| `command` | Yes | Shell command executed in the isolated snapshot. |
| `report` | JUnit/SARIF yes | Repository-relative structured report. Optional generic JSON for process. |
| `mode` | No | `differential` (default), `current-only`, or `custom-differential`. |
| `timeout` | No | Positive seconds per setup/run attempt; default 600. Process groups are killed on timeout on POSIX. |
| `retries` | No | 0–10 current-side retries after failure/uncertain execution; default 0. All attempts remain in evidence. |
| `setup` | No | Check-specific setup after global install/setup. |
| `needs` | No | IDs that execute first. Cycles and missing IDs are configuration errors. |
| `paths` | No | Glob scopes. No matching changed file yields `NOT_APPLICABLE`, without running the command. |
| `env` | No | Additional names to hash/redact for this check. |
| `tool_versions` | No | Additional version probes for this check. |
| `services` | No | Name → read-only health probe. Probe result is part of comparability. |

Unknown check fields are preserved as adapter metadata, allowing future adapter options without breaking config version 1.

## Command placeholders

- `{base}` and `{current}`: absolute snapshot paths, primarily for specialist differential tools.
- `{side}`: `base` or `current`.
- `{targets}`: quick-mode pytest targets. If omitted, selected targets are appended to a pytest JUnit command.

Only exact placeholders are replaced. Other braces are left untouched. Commands use the system shell intentionally; never run CatchDev manifests from untrusted sources without review.

## Adapter contracts

### Process

Without `report`, exit `0` produces one PASS observation. Nonzero produces a failure fingerprint from normalized stderr/stdout. Shell `126`/`127` is INFRA. With `report`, JSON may be an array or an object containing `findings`, `results`, or `observations`.

Recognized fields:

- Subject: `subject`, `id`, `name`, or `ruleId`.
- Status: `status` (`PASS`/`PASSED`/`OK`/`SUCCESS`, `SKIP`/`SKIPPED`, otherwise FAIL). Findings default to FAIL.
- Message: `message` or `description`.
- Category: `category` or `type`.
- Location: `location` or `path`.
- Severity: `severity`.

A nonzero command with no failing JSON observations is UNKNOWN, not PASS. Empty findings with exit zero are an explicit pass.

### JUnit

Requires a `testsuite`/`testsuites` document with at least one `testcase`. Cases normalize pass, failure, error, and skip. Fingerprints retain exception category and normalized assertion/error message while removing workspace paths, addresses, durations, line drift, and large ephemeral numbers. Empty or malformed reports are UNKNOWN.

### SARIF

Requires a SARIF object with a `runs` array. Results use stable `partialFingerprints` when supplied; otherwise CatchDev fingerprints rule, subject, normalized message, and path without line/column drift. Zero findings with exit zero is PASS. A nonzero empty/pass report is UNKNOWN.

## Dependency modes and attribution

A clean worktree is not a matched environment. CatchDev records Python, platform, configured tools, lockfiles, declared environment hashes, and service probes. `MATCHED` permits code-level attribution. `DECLARED_DIFFERENCES` records revision dependency changes. `UNCONFIRMED` downgrades NEW, CHANGED, and PRE_EXISTING to UNKNOWN because source causality is not established.

No local executor can record variables you do not declare. Put relevant runtime versions, environment names, and services in the manifest.

## Policy

See [EVIDENCE_AND_POLICY.md](EVIDENCE_AND_POLICY.md) for allowed states, exceptions, replay, and exit precedence.
