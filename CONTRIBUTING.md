# Contributing to CatchDev

## Development

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
python -m build
python -m twine check dist/*
```

Python 3.9–3.13, Linux, and macOS are tested. Keep runtime dependencies small and standard-library-first. Do not introduce an LLM into observation or policy decisions.

## Contribution priorities

High-value contributions add real execution fixtures, adapter compatibility, failure-fingerprint tests, environment comparability, documentation, and false-green regressions. New adapters must declare run/parse/compare capabilities honestly and retain raw output.

## Rules for engine changes

1. No unproven path may emit PASS.
2. Empty, skipped, malformed, missing, and unknown results are not passes.
3. Missing baseline evidence cannot create NEW attribution.
4. Same subject with a changed error fingerprint is CHANGED.
5. Green retries never delete earlier attempts.
6. Registry/service/tool failures are INFRA, not source regressions.
7. Observation and policy remain separate.
8. CLI, Action, hooks, and skill reuse the same engine.
9. Changes must not reset, clean, stage, commit, or check out the user's working tree.
10. Evidence/schema changes need compatibility fixtures and documentation.

## Tests

Unit-test parsers with realistic fixtures and use real temporary Git repositories for engine behavior. Test both observation and policy separately. Include failure reasons, not just successful cases. Run `python -m pytest --cov=catchdev --cov-report=term` before submitting.

## Commits and reviews

Keep changes focused. Explain any classification or schema compatibility impact. Update the complete guide, config reference, support matrix, examples, and changelog when user-visible behavior changes. Do not claim deferred SaaS, signing, mutation, or autodetection features exist.
