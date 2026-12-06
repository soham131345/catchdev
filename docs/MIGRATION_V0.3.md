# Migrating from v0.2 to v0.3

No `.catchdev.toml` v1 migration is required. Existing deterministic commands and `catchdev.evidence.v0` files remain valid. `catch replay` remains available; `catch replay-policy FILE --offline` is the explicit alias.

AI files are additive. Deleting `.catchdev/ai/` and every agent request leaves verification and replay unchanged. Existing unsigned evidence stays unsigned. Signing creates a separate envelope and never rewrites the original file.

History is a new SQLite database, not a modification of v0.2 artifacts:

```bash
catch history add old-v02-evidence.json --store .catchdev/history/history.db
```

Team migration is idempotent through `001.sql`. Policy JSON bundles are optional. Existing TOML allowlists and exceptions continue to work. New authoritative CI bundles must resolve from a protected ref. The support matrix distinguishes Preview AI, Beta team/signing, and Stable deterministic compatibility.
