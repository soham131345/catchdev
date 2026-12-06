# CatchDev

**AI proposes. Every check decides.**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24900373.svg)](https://doi.org/10.5281/zenodo.24900373)
[![Agensi Catch skill 0.1.2](https://img.shields.io/badge/Agensi_Catch_Skill-0.1.2-8F63DD)](https://www.agensi.io/skills/catch-what-did-your-ai-agent-just-break)

Run base and current, see exactly which checks your change broke, and give coding agents a bounded repair loop grounded in deterministic evidence.

CatchDev runs the checks your repository already uses—tests, lint, security, API contracts, migrations, builds, and arbitrary commands—against isolated base and current snapshots. It separates introduced failures from inherited ones, preserves retries, records environment comparability, and refuses to call incomplete evidence a pass.

```text
NEW           unit:demo.introduced       base passed; current failed
PRE_EXISTING  unit:demo.inherited        identical failure fingerprint at base
NEW           security:DEMO001:app.py    finding exists only at current
RESULT: FAIL · exit 1
```

**One diff. Every check. No false green.** CatchDev is deterministic: no model writes its observations or policy verdict. v0.3 adds optional agent, Gemini, Ollama, Anthropic, and OpenAI-compatible advisory workflows, scoped repair proposals, regression-test proof, SQLite history, policy bundles, exception audits, and Ed25519 evidence authentication.

![CatchDev terminal demo: inherited and new failures, a new SARIF finding, and validated evidence](demo/demo.gif)

**Product website:** [soham131345.github.io/catchdev](https://soham131345.github.io/catchdev/) once the included GitHub Pages workflow is enabled and deployed. The website source lives in [website/](website/).

## v0.3 advisory repair loop

```bash
# Deterministic engine never needs AI.
catch verify --base origin/main

# Existing agent: zero CatchDev API expenditure.
catch repair --provider agent --print-request
catch repair --provider agent --accept-proposal proposal.json --approve

# Optional local or hosted explanation.
catch explain --ai --provider ollama --model qwen3:8b catch-evidence.json
catch explain --ai --provider gemini --model YOUR_AVAILABLE_MODEL --allow-external catch-evidence.json
```

AI commands are **Preview**. Team history, policy, exceptions, and signatures are **Beta**. AI output is schema-validated, redacted, bounded, cited, and stored separately. Patches need approval and cannot touch policy, evidence, CI workflows, signing material, or tests by default. Only fresh deterministic verification can close the repair loop.

```bash
catch history add catch-evidence.json
catch policy validate examples/catchdev.policy.json
catch evidence sign catch-evidence.json --key-file ~/safe/private.pem
catch gate catch-evidence.json --signature catch-evidence.json.sig.json --public-key ~/safe/public.pem
```

Read [AI providers](docs/AI_PROVIDERS.md), [AI security](docs/AI_SECURITY.md), [team and policy](docs/TEAM_AND_POLICY.md), and the [v0.3 acceptance status](docs/V0.3_ACCEPTANCE.md).

## Install and run

Requires Python 3.9+ and Git. Linux and macOS are the v0.2 support targets.

```bash
pip install catchdev
# or, without a permanent install:
uvx catchdev verify --base origin/main
```

Create a pytest starter in your repository:

```bash
catch init
# Review .catchdev.toml, especially the base ref and install command.
catch verify --base origin/main
```

Outputs:

- `catch-evidence.json` — versioned, digest-checked, unsigned execution evidence.
- `catch-report.md` — portable PR/Markdown report.
- `.catchdev/logs/<run-id>/` — raw stdout/stderr and copied structured reports, kept locally.

CatchDev does not change your source working tree. Base runs in a temporary detached worktree; current uses a snapshot that includes tracked modifications and non-ignored untracked files.

## A complete multi-check manifest

```toml
version = 1

[run]
base = "origin/main"
dependencies = "revision-deps" # or "same-deps" to hold declared lockfiles constant
install = "uv sync --frozen"  # optional; runs independently in each snapshot
env = ["DATABASE_URL"]          # values are hashed in evidence, never printed

[checks.unit]
runner = "junit"
command = "pytest -q --junitxml=catch-unit.xml"
report = "catch-unit.xml"
timeout = 600
retries = 1

[checks.security]
runner = "sarif"
command = "semgrep scan --sarif --output catch-security.sarif ."
report = "catch-security.sarif"

[checks.migrations]
runner = "process"
command = "squawk migrations/*.sql"
mode = "current-only" # honest current observation, not differential proof

[policy]
allow = ["PASS", "PRE_EXISTING", "RESOLVED", "NOT_APPLICABLE"]
```

Run `catch list-checks` to inspect execution order and capabilities. See [examples/](examples/) for Python, Node, polyglot, generic JSON, policy exception, and Action configurations.

## Outcome semantics

| State | Meaning |
|---|---|
| `PASS` | A named observation passed in a named environment. |
| `NEW` | Current failed and base passed or did not contain the finding. |
| `PRE_EXISTING` | Both failed with the same normalized failure fingerprint. |
| `CHANGED` | The same subject failed at both revisions, but its fingerprint changed. |
| `RESOLVED` | Base failed and current passed or no longer contains the finding. |
| `FLAKY` | A preserved earlier current attempt failed and a retry passed. |
| `INFRA` | Setup, timeout, missing command, service, or execution failure. |
| `SKIPPED` | The adapter explicitly reported a skip; skip is not silently pass. |
| `NOT_APPLICABLE` | A path-scoped check had no matching changed files. |
| `UNKNOWN` | Missing/malformed/empty evidence, unavailable comparison, or current-only failure. |

Only states in `policy.allow` pass. Environment mismatches downgrade code-level attribution to `UNKNOWN`. Current-only passes say nothing about the base; current-only failures are not mislabeled `NEW`.

### Exit codes

| Code | Verdict | Meaning |
|---:|---|---|
| `0` | `PASS` | Every observation is allowed by policy. |
| `1` | `FAIL` | New/changed regression or another policy failure. |
| `2` | `ERROR` | Execution, setup, configuration, Git, or infrastructure error. |
| `3` | `UNKNOWN` | Unknown, skipped, or flaky evidence is insufficient. |
| `4` | `EXCEPTION_REQUIRED` | A state requiring a valid, bound exception has none. |

Infrastructure outranks unknown, which outranks exception-required, which outranks an ordinary policy failure.

## Validate, explain, and replay offline

```bash
catch validate catch-evidence.json
catch explain catch-evidence.json
catch replay catch-evidence.json
catch replay catch-evidence.json --policy stricter-policy.toml
```

Validation checks the published JSON schema and content digest. Replay reevaluates policy only; it never executes commands found in evidence. A digest is accidental-tamper detection, **not** a signature or cryptographic attestation.

## Optional features

- **Quick affected-pytest mode:** `catch verify --quick`. The AST selector is only an optimization. Non-Python changes or empty selections trigger the full configured suite; no selection is allowed to become a green run.
- **PyPI dependency plugin:** set `run.dependency_check = true` or pass `--deps`. Registry/network failures are `INFRA`, not package-risk verdicts. `--fail-on-suspicious` turns suspicious packages into policy failures.
- **Redacted logs:** `--redact-logs` replaces values of variables declared in `run.env` and check `env`. Review logs before sharing; redaction cannot detect every secret.
- **Legacy CLI:** `catch --staged`, `catch --commit HEAD~1`, `--all-tests`, `--skip-deps`, and `--output report.md` remain available. Prefer the manifest engine for enforcement.

## GitHub Action

```yaml
name: Differential verification
on: [pull_request]
permissions:
  contents: read
  pull-requests: write
  statuses: write
jobs:
  catchdev:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: soham131345/catchdev@v0.3.0
        with:
          base: origin/${{ github.base_ref }}
          redact-logs: "true"
```

The Action uploads artifacts, updates one sticky PR comment, publishes `catchdev/verify`, and preserves the engine exit code. Fork PRs normally cannot write comments/statuses; those optional publication steps warn without changing the verification result. Use `pull_request`, not secrets-bearing `pull_request_target`, for untrusted code.

## Hooks and coding agents

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/soham131345/catchdev
    rev: v0.3.0
    hooks:
      - id: catch
        stages: [pre-push]
```

Copy [skills/catch/SKILL.md](skills/catch/SKILL.md) to `~/.claude/skills/catch/SKILL.md`. The agent must read structured evidence and respect exits `2`, `3`, and `4`; it cannot rewrite observations or invent exceptions.

## Compatibility and limits

| Adapter | Runs commands | Parses | Compares |
|---|---|---|---|
| `process` | Any shell command | Exit code; optional generic JSON findings | Process result or finding fingerprints |
| `junit` | Any JUnit-producing test runner | Test cases, errors, failures, skips, durations | Case + normalized failure fingerprint |
| `sarif` | Any SARIF 2.1.0 producer | Rules, messages, locations, levels, partial fingerprints | Finding fingerprints across revisions |

“Runs any command” does not mean CatchDev deeply understands every ecosystem. Add specialist tools such as Semgrep, oasdiff, Squawk, or your own scripts through configuration. CatchDev is not a CI engine, test generator, SAST rule library, auto-remediation bot, cloud flake warehouse, or proof that code is bug-free.

## Reproducible demo and documentation

```bash
python demo/differential_demo.py
# Keep the generated repository and artifacts:
python demo/differential_demo.py --output /tmp/catchdev-demo
```

- [AI provider guide](docs/AI_PROVIDERS.md) · [AI security](docs/AI_SECURITY.md) · [Team, policy, and signatures](docs/TEAM_AND_POLICY.md)
- [Migration guide](docs/MIGRATION_V0.3.md) · [Benchmark status](docs/BENCHMARKS.md) · [v0.3 acceptance](docs/V0.3_ACCEPTANCE.md)
- **[Complete guide](docs/COMPLETE_GUIDE.md)** — architecture, every option, setup, deployment, troubleshooting, security, and development.
- **[Launch and company playbook](docs/LAUNCH_AND_COMPANY_PLAYBOOK.md)** — beginner-friendly ordered release, user discovery, monetization, enterprise, and company-formation steps.
- [Configuration reference](docs/CONFIGURATION.md)
- [Evidence and policy](docs/EVIDENCE_AND_POLICY.md)
- [GitHub Action guide](docs/GITHUB_ACTION.md)
- [Support matrix and limitations](docs/SUPPORT_MATRIX.md)
- [Architecture decision](docs/ADR-001-differential-execution.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## License

MIT
