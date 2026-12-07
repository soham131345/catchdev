# CatchDev v0.3 Beta acceptance gate

This is an external acceptance process, not a CatchDev CLI command. Do not mark v0.3 Beta merely because it is published or because its local tests pass.

## Entry criteria already required

- v0.3.1 is publicly installable from PyPI.
- The v0.3.1 GitHub release is explicitly marked Preview.
- The full automated test suite passes on supported release targets.
- Live Gemini and Ollama advisory-output checks succeeded without changing deterministic verdicts.
- External testers can report trials through the Beta trial issue form.

## Running the trial programme

1. Recruit at least five external developers or teams with real repositories. Do not count your own repositories, anonymous signups, or demonstrations you performed for someone as external trials.
2. Ask each tester to create a clean Python environment and install with `python -m pip install catchdev==0.3.1`.
3. Ask them to run `catch init`, review `.catchdev.toml`, and run `catch verify --base main` (substituting their actual base branch).
4. Have them test an introduced failure and, where possible, an inherited failure.
5. Ask for a second run without the maintainer guiding them.
6. Collect one completed Beta trial issue per developer or team. Separate defects into normal bug issues and link them from the trial.
7. Never request private source, credentials, API keys, signing keys, or unredacted evidence. Public feedback must be redacted.

## Trial ledger

Keep this ledger factual. Link the submitted issue only after it exists.

| Trial | Developer or team | Real repository type | Trial issue | First run | Introduced failure | Inherited failure | Independent second run | Defects triaged |
|---|---|---|---|---|---|---|---|---|
| 1 | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending |
| 2 | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending |
| 3 | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending |
| 4 | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending |
| 5 | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending |

## Promotion review

Beta promotion requires all of the following:

- [ ] Five distinct external developers or teams completed real-repository trials.
- [ ] Each trial has a submitted, sufficiently detailed public issue or a referenced redacted record.
- [ ] At least one tester completed a successful second run without maintainer guidance.
- [ ] Installation, verdict, and differential-classification defects are linked and triaged.
- [ ] Confirmed release-blocking defects have fixes and regression tests.
- [ ] The full automated suite passes after all accepted fixes.
- [ ] Any fixed package is published under a new version; released artifacts are never replaced.
- [ ] Documentation and support labels match what was actually tested.
- [ ] The remaining limitations are explicitly recorded in the release notes.

Five trials are acceptance evidence, not proof of product-market fit, enterprise readiness, security certification, or company formation.
