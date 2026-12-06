# GitHub Action guide

## Minimal workflow

```yaml
name: CatchDev
on: [pull_request]
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: soham131345/catchdev@v0.3.0
        with:
          base: origin/${{ github.base_ref }}
          comment: "false"
          commit-status: "false"
```

Add `pull-requests: write` for sticky comments and `statuses: write` for the commit status. Artifact upload requires only the default artifact capability.

## Inputs

| Input | Default | Purpose |
|---|---|---|
| `base` | empty | Overrides `run.base`. Non-owner-qualified refs are fetched from `origin`. |
| `config` | `.catchdev.toml` | Manifest path. |
| `quick` | `false` | Enables optional affected-pytest selection. |
| `dependencies` | empty | `true`/`false` overrides the PyPI plugin setting. |
| `redact-logs` | `true` | Redacts declared environment values in saved logs. |
| `comment` | `true` | Creates/updates the comment containing `<!-- catchdev-report -->`. |
| `commit-status` | `true` | Publishes `catchdev/verify`. |
| `upload-artifacts` | `true` | Uploads JSON, Markdown, and `.catchdev/logs/`. |
| `python-version` | `3.12` | Python used to install/run CatchDev. |
| `github-token` | workflow token | Token for optional comment/status calls. |

Legacy inputs remain: `all-tests` disables quick selection, `skip-deps` disables dependencies, and `fail-on-suspicious` upgrades suspicious dependency results.

## Outputs

- `verdict`: `PASS`, `FAIL`, `ERROR`, `UNKNOWN`, or `EXCEPTION_REQUIRED`.
- `exit-code`: `0`–`4`.
- `evidence`: `catch-evidence.json`.
- `report`: `catch-report.md`.

The run step always completes internally so artifacts, comments, and status can be produced. A final step restores the exact nonzero result. A missing evidence-producing step is still an error.

## Forks and security

Run untrusted PR code with `pull_request`, not `pull_request_target`. Keep secrets unavailable and permissions minimal. GitHub normally gives fork PRs a read-only token, so comment/status publication can fail; those publication steps use `continue-on-error` and do not rewrite the actual verification result. Artifact publication still consumes Actions storage and may expose sensitive logs, so disable `upload-artifacts` or use redaction when appropriate.

For higher-risk repositories, use disposable runners, network restrictions, service isolation, and no production credentials. CatchDev executes repository commands and cannot sandbox hostile code by itself.

## Merge-base behavior

Use `actions/checkout` with `fetch-depth: 0`. CatchDev resolves the merge-base between the requested base and `HEAD`; it does not assume `HEAD~1`, which breaks under squash merges and multi-commit branches. Missing/shallow bases return exit `2`, never a green result.

## Branch protection

Require the workflow job or the `catchdev/verify` status only after confirming repository permissions. A required status with publication disabled may not appear; the workflow job conclusion remains authoritative.

## v0.3 inputs

`policy-bundle` and `policy-protected-ref` replay authoritative JSON policy from a protected Git ref. `evidence-artifact` selects the evidence filename. `history-upload` stores each finalized run separately in SQLite. `ai-mode` defaults to `none`; advisory AI never supplies the required status. `allow-external-ai` is a separate explicit consent gate. `signature-file`, `signature-public-key`, and `trusted-key-id` enable detached signature verification.

Fork pull requests do not run the AI advisory step through the Action. Continue to use `pull_request`, never secrets-bearing `pull_request_target` for untrusted repository code. AI and signing private keys must remain in approved secret stores and outside fork execution.
