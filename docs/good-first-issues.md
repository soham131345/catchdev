# Good first issues

1. **Adapter fixtures:** Add anonymized JUnit/SARIF/generic JSON samples from a real tool, including malformed, empty, finding, skip, and changed-fingerprint cases.
2. **Specialist recipes:** Contribute a tested oasdiff, Buf, Squawk, Semgrep, ESLint, Go, Rust, Java, or .NET manifest. Document whether it runs, parses, and compares; do not claim unsupported semantics.
3. **Environment probes:** Improve runtime/version and service fingerprint recipes without recording raw secret values.
4. **Windows verification:** Exercise snapshot, timeout, shell exit, and path behavior on Windows and add CI coverage before claiming full v0.2 support.
5. **Accessibility and report clarity:** Improve terminal/Markdown explanations without changing deterministic observation or policy semantics.
6. **Evidence compatibility:** Add consumer examples and forward/backward compatibility fixtures for the versioned schema.
7. **Public correctness corpus:** Add controlled pass/fail/changed/resolved/flaky/infra/unknown repositories with separate expected observations and policy decisions.

Avoid baseline caching keyed only by ref/test ID. Any cache must include source, lockfiles, tools, declared environment, services, adapter version, and command; correctness is more important than a near-instant but invalid comparison.
