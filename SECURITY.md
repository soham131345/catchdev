# Security policy

## Reporting

Report vulnerabilities privately through GitHub Security Advisories at <https://github.com/soham131345/catchdev/security/advisories/new>. Include the CatchDev version, OS/Python/Git versions, a minimal reproduction, expected/actual verdict, and whether the issue can create a false PASS. Do not attach secrets or proprietary logs.

## Trust boundaries

CatchDev executes configured repository commands with the caller's privileges. It is not a sandbox. Review `.catchdev.toml` and setup scripts. For untrusted pull requests, use `pull_request`, least-privilege tokens, no secrets, isolated services, and disposable runners where appropriate. Never use `pull_request_target` merely to enable comments on untrusted code.

Raw logs and copied reports can contain secrets or proprietary source. They remain local unless explicitly uploaded. Declare sensitive variable names and use `--redact-logs`; review artifacts anyway. Evidence environment values are hashed, but commands themselves are recorded and should not embed credentials.

Evidence JSON is unsigned. Its digest detects accidental modification, not a malicious producer. A signing service or admission gate must authenticate producers when required.

## Security-critical defects

Treat false PASS, NEW attribution without a usable base, exception bypass, secret leakage, or execution outside the intended snapshot as high-priority defects. Add a regression test before release. Older v0.1 releases must not be used as commercial enforcement gates because empty/unknown results could exit successfully.
