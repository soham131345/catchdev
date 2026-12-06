# CatchDev v0.3 complete guide

This guide covers the deterministic v0.2-compatible core and the v0.3 Preview AI and Beta team foundations. It explains what was built, how to install and operate it, how every major subsystem behaves, and how to verify a local checkout.

For the ordered release, user-onboarding, monetization, enterprise, and company-formation process, see [Launch and company playbook](LAUNCH_AND_COMPANY_PLAYBOOK.md).

## 1. What the completed product is

CatchDev is a local differential verification runner. It executes your existing checks against both a base revision and an isolated snapshot of current work, translates results into common observations, classifies changes, applies policy, and emits terminal, Markdown, JSON, and raw-log artifacts.

Its exact promise is:

> Here is what this change introduced, what was already broken, and what could not be verified.

It does not claim code is correct, agents are honest, or every tool has identical semantics. There is no AI decision in the enforcement path.

## 2. Requirements and installation

Requirements:

- Python 3.9 or newer.
- Git with worktree support.
- The tools used by your checks (`pytest`, `semgrep`, `npm`, `oasdiff`, etc.) installed or installed by your setup command.
- An accessible base ref and merge-base.

Install from PyPI when v0.3.0 is published:

```bash
pip install catchdev
```

Install this checkout directly:

```bash
cd CatchDev
python -m pip install -e .
catch --version
```

Run without a permanent installation after publication:

```bash
uvx catchdev verify --base origin/main
```

For development:

```bash
python -m pip install -e '.[dev]'
python -m pytest
python -m build
python -m twine check dist/*
```

## 3. First verified run

Inside the repository to verify:

```bash
catch init
```

This creates a pytest/JUnit manifest. Review it before execution. Set the real base, installation command, environment names, and services. Then run:

```bash
catch verify --base origin/main
```

To test without a remote, a local branch works:

```bash
catch verify --base main
```

Successful output means the named observations are allowed under policy. It does not mean every test in existence passed.

## 4. Command reference

### `catch verify`

```text
--base REF                 Override run.base.
--config FILE             Manifest; relative paths resolve inside --repo.
--repo DIRECTORY          Repository to verify; default current directory.
--quick                   Enable affected-pytest optimization.
--deps / --no-deps        Override optional PyPI plugin.
--fail-on-suspicious     Make suspicious dependency results policy failures.
--redact-logs             Remove declared environment values from saved logs.
--output-json FILE        Evidence destination; default catch-evidence.json.
--output-md FILE          Markdown destination; default catch-report.md.
--artifact-dir DIRECTORY  Raw logs/reports; default .catchdev.
```

Pass an empty output path to disable that file. Verification failures return their documented code rather than suppressing output.

### `catch list-checks`

Displays topologically ordered checks, runner, mode, timeout, retries, dependencies, comparison support, and exact configured command.

### `catch validate FILE`

Validates against the bundled evidence schema and verifies the whole-content digest. `--skip-digest` performs schema-only validation.

### `catch explain FILE`

Shows revision identity, commands, attempts, errors, observations, classifications, and policy reasons. No repository command is executed.

### `catch replay FILE`

Reapplies original policy offline. `--policy FILE` substitutes a policy table. The process exit is the replayed exit code. No command from evidence is executed.

### `catch init`

Creates a safe pytest starter. Existing configuration is not replaced unless `--force` is explicit.

### Legacy `catch`

The original entry remains:

```bash
catch --staged
catch --commit HEAD~1
catch --all-tests
catch --skip-deps
catch --fail-on-suspicious
catch --output report.md
```

Legacy no-tests now exits `3`, fixing the v0.1 false-green behavior. New enforcement should use `catch verify`.

## 5. Execution architecture

The execution sequence is:

1. Parse and strictly validate manifest version, check IDs, runners, modes, timeouts, retries, dependencies, and policy.
2. Resolve `HEAD`, base commit, merge-base, changed files, dirty state, and a digest of tracked plus non-ignored untracked source content.
3. Create a detached temporary base worktree.
4. Copy current tracked and non-ignored untracked files into a separate temporary snapshot. Deleted tracked files stay deleted. CatchDev artifacts and caches are excluded.
5. In `same-deps` mode, copy declared current lockfiles into base before setup.
6. Topologically order checks and apply path scopes.
7. Run global install, global setup, and check setup separately on each applicable side.
8. Execute base/current for differential checks, only current for current-only checks, or current with `{base}`/`{current}` paths for custom-differential specialist tools.
9. Capture start/end/duration, exit/signal/timeout, raw stdout/stderr digests, copied report, parser result, and environment fingerprint for every attempt.
10. Retry only current failures or uncertain executions up to the configured limit. Preserve every attempt.
11. Normalize observations and compare stable subjects/fingerprints.
12. Downgrade attribution when environments are unconfirmed.
13. Apply allowlist and bound exceptions with deterministic exit precedence.
14. Write unsigned evidence, Markdown, terminal summary, and local logs; remove temporary source snapshots.

The original working tree is never checked out, reset, staged, cleaned, or committed by CatchDev.

## 6. Source layout

```text
src/catchdev/
  cli.py             command surface and legacy compatibility
  config.py          strict TOML models and dependency ordering
  engine.py          execution, retries, classification, policy
  gitops.py          merge-base, tree digest, isolated snapshots
  environment.py     tool/lockfile/env/service fingerprints
  adapters.py        process, JSON, JUnit, SARIF normalization
  fingerprints.py    stable failure and content digests
  models.py          versioned evidence dataclasses and states
  evidence.py        schema validation, integrity, offline replay
  output.py          terminal and Markdown rendering
  differ.py          legacy diff/dependency extraction
  mapper.py          optional Python AST selector
  runner.py          legacy affected-pytest baseline runner
  report.py          legacy terminal/Markdown output
  depcheck.py        optional PyPI metadata plugin
  schemas/           bundled evidence JSON Schema
action.yml            composite GitHub Action
skills/catch/         deterministic coding-agent policy
examples/             copyable manifests and workflow
demo/                 reproducible multi-check demonstration
tests/                unit, integration, CLI, and false-green regressions
```

## 7. Configuration recipes

Full field documentation is in [CONFIGURATION.md](CONFIGURATION.md). The most useful patterns are below.

### Python tests with retries

```toml
[checks.unit]
runner = "junit"
command = "pytest -q --junitxml=unit.xml"
report = "unit.xml"
retries = 1
timeout = 600
```

A failed first attempt followed by a pass is FLAKY, not PASS.

### Semgrep SARIF

```toml
[checks.security]
runner = "sarif"
command = "semgrep scan --sarif --output security.sarif ."
report = "security.sarif"
```

Only net-new or changed findings block by default. Inherited identical fingerprints can be allowed.

### OpenAPI specialist comparison

```toml
[checks.api]
runner = "process"
command = "oasdiff breaking {base}/openapi.yaml {current}/openapi.yaml --format json"
mode = "custom-differential"
```

The specialist performs the differential operation. CatchDev retains the exact paths, command, output, and policy decision without pretending to reimplement oasdiff.

### Current-only migration lint

```toml
[checks.migrations]
runner = "process"
command = "squawk migrations/*.sql"
mode = "current-only"
paths = ["migrations/**"]
```

Pass is a current observation. Failure is UNKNOWN because no base comparison exists.

### Generic JSON findings

```toml
[checks.custom]
runner = "process"
command = "./verify.sh --json findings.json"
report = "findings.json"
```

See the configuration reference for accepted JSON fields. A nonzero command plus a report containing no failures is UNKNOWN.

### Monorepo path scopes

```toml
[checks.frontend]
runner = "junit"
command = "npm test -- --reporters=jest-junit"
report = "junit.xml"
paths = ["web/**", "package-lock.json"]
```

No matching changed file yields NOT_APPLICABLE. The command is not run and is not represented as a passing test suite.

### Matched setup and services

```toml
[run]
install = "uv sync --frozen"
setup = "./scripts/start-test-services.sh"
env = ["DATABASE_URL"]
tool_versions = { python = "python --version", uv = "uv --version" }
services = { postgres = "pg_isready -h localhost" }
```

Declare every variable that can change behavior. Undeclared hidden state cannot be compared.

## 8. Failure and environment semantics

The state machine is PASS, NEW, PRE_EXISTING, CHANGED, RESOLVED, FLAKY, INFRA, SKIPPED, NOT_APPLICABLE, and UNKNOWN.

Important edge behavior:

- Empty JUnit suite: UNKNOWN/3.
- Missing or malformed JUnit/SARIF/JSON: UNKNOWN/3.
- Base unavailable: command fails before execution with ERROR/2; no NEW attribution.
- Base adapter unusable: UNKNOWN/3, not NEW.
- Current timeout: INFRA/2.
- Missing shell command (`126`/`127`): INFRA/2.
- Setup/install failure: INFRA/2.
- Current-only failure: UNKNOWN/3, not NEW.
- Explicit skip: SKIPPED/3 under default policy.
- Green retry after failure: FLAKY/3, with original failure retained.
- Same test ID but new exception/assertion: CHANGED/1.
- Same failure fingerprint on both sides: PRE_EXISTING, allowed by default.
- Base failure now passing: RESOLVED, allowed by default.
- Runtime/environment mismatch: NEW/CHANGED/PRE_EXISTING becomes UNKNOWN/3.
- Registry timeout/429/500: dependency INFRA/2, not a suspicious-package claim.

See [EVIDENCE_AND_POLICY.md](EVIDENCE_AND_POLICY.md) for policy and exception syntax.

## 9. Optional quick mode

```bash
catch verify --quick
```

Quick mode applies only to JUnit commands containing `pytest`. It builds the existing Python AST reverse-import graph without writing a cache into your working tree. Changed Python test functions and importers are selected where possible. If any changed path is non-Python or no target is found, CatchDev runs the full configured command.

This is explicitly a speed optimization, not proof of complete selection. Dynamic imports, data-driven behavior, fixtures, plugins, and non-Python resources can defeat static selection. Keep full mode for authoritative CI.

## 10. Optional dependency plugin

Enable in the manifest:

```toml
[run]
dependency_check = true
fail_on_suspicious = false
```

Or use `--deps`. It checks newly detected Python imports/manifests against PyPI and PyPI Stats, including imports in non-ignored untracked source files. Missing packages, very young low-usage packages, and similar popular names are reported. These are heuristics, not a complete supply-chain security product. Network and registry failures are INFRA.

## 11. GitHub Actions deployment

Copy `examples/github-action.yml` into `.github/workflows/catchdev.yml`, install `.catchdev.toml`, and use full checkout history. The Action:

1. Installs the Action's own CatchDev package.
2. Optionally fetches an explicit base.
3. Runs verification while capturing the exit code.
4. Uploads evidence/report/raw logs.
5. Creates or updates one sticky PR comment.
6. Publishes `catchdev/verify` commit status.
7. Restores the original result.

Use least-privilege `pull_request` workflows for forks. Do not expose secrets to untrusted code through `pull_request_target`. See [GITHUB_ACTION.md](GITHUB_ACTION.md) for all inputs and fork behavior.

## 12. Hooks and agents

Pre-push configuration:

```yaml
repos:
  - repo: https://github.com/soham131345/catchdev
    rev: v0.3.0
    hooks:
      - id: catch
        stages: [pre-push]
```

`catch-legacy` remains available separately. The system language is intentional so checks use the project's tool environment.

For Claude Code, install `skills/catch/SKILL.md` under `~/.claude/skills/catch/`. The skill tells the agent when to run, how to interpret structured outcomes, and when to stop. It cannot modify the engine's verdict or manufacture approvals.

## 13. Evidence handling and security

Evidence paths are relative to the artifact root. Raw log and report digests support inspection and accidental-tamper detection. The whole evidence digest is checked by `catch validate`.

This is not a signed attestation. A malicious producer can regenerate both content and digest. Bind producer identity and signatures in an external admission system if needed.

Use `--redact-logs` and declare sensitive variable names. Redaction only knows declared values; inspect artifacts for tokens, connection strings, personal data, and proprietary source before upload. The CLI never uploads them automatically.

CatchDev executes repository commands with your permissions. Review manifests and setup scripts, isolate services, use disposable CI runners for untrusted changes, and restrict networks/credentials where needed.

## 14. Demo and validation

Run the no-network demo:

```bash
python demo/differential_demo.py
```

Expected result: one inherited unit failure, one introduced unit failure, one introduced SARIF finding, and process exit `1`. Keep the repository with `--output /tmp/catchdev-demo`.

Validate the checkout:

```bash
python -m pytest -q
python -m build
python -m twine check dist/*
python -m pip check
```

The correctness suite uses real temporary Git repositories for base/current execution and includes dedicated false-green tests for empty suites, empty/malformed output, missing tools, missing reports, timeouts, setup failures, changed fingerprints, missing bases, retry history, and environment mismatch.

For this handoff, the Python 3.12 verification run completed with **74 passing tests and 82.37% branch-aware coverage**. The no-network demo produced the expected FAIL/1 result; evidence validation and offline policy replay succeeded. Wheel and source distribution metadata passed Twine checks, dependencies passed `pip check`, and the wheel was installed and exercised in a clean virtual environment. GitHub-hosted operating-system/version matrix jobs still run after you push the repository.

## 15. Troubleshooting

### `configuration not found` or `no checks configured`

Run from the intended repository, pass `--repo`, or create `.catchdev.toml`. The new engine deliberately has no implicit test command.

### `git merge-base` or base verification fails

Fetch full history and the base branch:

```bash
git fetch --no-tags --prune origin main
catch verify --base origin/main
```

A missing base is never treated as a clean comparison.

### Everything is UNKNOWN because environments differ

Inspect the `environments` section with `catch explain`. Align runtime/tool probes and declared variables. Use `same-deps` to isolate source behavior or `revision-deps` to test actual revision dependencies. Do not bypass UNKNOWN merely to obtain green.

### Report was not created

Check the working directory in the exact command and `report` path. Paths are relative to the snapshot root, not necessarily a subdirectory changed by `cd`; include `../` in the command's output path when needed.

### A scanner exits nonzero on findings

This is supported when the report contains failing observations. A nonzero exit with no failing observations is UNKNOWN because an execution error cannot be distinguished from a clean scan.

### Pre-existing failure became CHANGED

The failure category or normalized message changed. Inspect both attempt logs and fingerprints. This is intentional: the same test ID alone is not enough to call a failure inherited.

### Retry passed but result is FLAKY

That is intentional. Preserve and investigate the earlier failed attempt rather than hiding it.

### Fork PR comment/status was not published

Fork tokens are commonly read-only. The verification job and artifact still carry the result. Do not move untrusted execution to `pull_request_target` just to enable comments.

### Legacy `pytest` selection finds nothing

Use `catch verify` full mode. Legacy empty selection is UNKNOWN/3 by design, never success.

## 16. Release checklist

1. Update `pyproject.toml`, `__init__.py`, and `CHANGELOG.md` together.
2. Run the complete test matrix and build distributions.
3. Run the reproducible demo and inspect JSON/Markdown/log artifacts.
4. Validate and replay the generated evidence.
5. Test the Action on same-repository and fork PRs with minimal permissions.
6. Review docs for unsupported claims and ensure deferred capabilities are not presented as shipped.
7. Tag `v0.3.0`, publish distributions, then verify `pip install catchdev==0.3.0` in a clean environment.

## 17. Scope completion

Shipped in this repository: false-green fixes, versioned evidence and schema, process/JUnit/SARIF/generic JSON adapters, base/current snapshots, setup/commands/environment records, all core outcome states, explicit exits, manifest configuration, retries, path scopes, policy presets/exceptions, offline validation/explanation/replay, Action artifacts/sticky comment/status, agent skill, hooks, optional quick selection, optional dependency checks, terminal/Markdown output, public demo, examples, and correctness tests.

Explicitly deferred rather than faked: auto-remediation, LLM verdicts, hosted history/dashboard, SSO/RBAC, cryptographic signing service, mutation orchestration, benchmark statistics, and universal language autodetection. The support matrix defines these boundaries.

## v0.3 extension guides

- [AI providers](AI_PROVIDERS.md)
- [AI security and bounded repair](AI_SECURITY.md)
- [Team history, policy, exceptions, signatures, gates, and team API](TEAM_AND_POLICY.md)
- [Migration](MIGRATION_V0.3.md)
- [Benchmark and compatibility](BENCHMARKS.md)
- [Acceptance status](V0.3_ACCEPTANCE.md)
