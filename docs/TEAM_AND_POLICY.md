# Team history, policy, exceptions, and signatures Beta

## SQLite history

```bash
catch history add catch-evidence.json --store .catchdev/history/history.db
catch history list --store .catchdev/history/history.db
catch history show RUN_ID --store .catchdev/history/history.db
catch history compare LEFT_ID RIGHT_ID --store .catchdev/history/history.db
catch history recurrent --store .catchdev/history/history.db
catch history unknown --store .catchdev/history/history.db
catch history retention --days 30 --store .catchdev/history/history.db
```

Writes are transactional and migrated. Runs, revisions, checks, observations, attempts, policy decisions, exceptions, AI metadata, and retention state have dedicated records. Raw logs stay external with digest and location references. SQLite is for a single team runner. The storage protocol allows a future PostgreSQL implementation.

## Versioned policy

See `examples/catchdev.policy.json`. Validate and explain:

```bash
catch policy validate examples/catchdev.policy.json
catch policy explain examples/catchdev.policy.json
catch replay-policy catch-evidence.json --policy catchdev.policy.json --offline
```

Replay reports evidence and policy digests. A new replay never rewrites history. CI resolves authoritative policy from a protected Git ref through the Action. Local SQLite identity fields are audit labels, not authenticated identity.

## Exception lifecycle

```bash
catch exceptions approve unused-id --repository repo --check unit --reason "Documented migration risk" --expires 2027-01-31T00:00:00+00:00 --requester developer --approver lead
catch exceptions list
catch exceptions audit EXCEPTION_ID
catch exceptions revoke EXCEPTION_ID --actor lead --reason "Resolved"
```

Approval and revocation create separate audit events. Expiry is enforced in open-exception queries. Repository, check, fingerprint or scope, reason, requester, approver, creation, and expiry are bound. Missing evidence is not excused unless authoritative policy explicitly permits that risk.

## Ed25519 evidence authentication

```bash
catch evidence generate-key --private-key ~/safe/catchdev-private.pem --public-key ~/safe/catchdev-public.pem
catch evidence sign catch-evidence.json --key-file ~/safe/catchdev-private.pem
catch evidence verify catch-evidence.json.sig.json --evidence catch-evidence.json --public-key ~/safe/catchdev-public.pem --trusted-key KEY_ID
catch gate catch-evidence.json --signature catch-evidence.json.sig.json --public-key ~/safe/catchdev-public.pem --required-check unit
```

Canonical JSON is UTF-8 with sorted keys and stable separators. The signature covers exact evidence content. The detached envelope contains digest, algorithm, key ID, time, and signature. Keep private keys outside the repository and never expose them to AI or fork PRs.

A signature proves possession of a private key over exact bytes. It does not prove honest commands, sufficient tests, or a trusted producer. Trusted-key mapping and subject revision checks are separate gate options.

## DSSE and in-toto compatibility export

```bash
catch evidence export-dsse catch-evidence.json --output catchdev.dsse.json --signature catch-evidence.json.sig.json
```

The generic Statement v1 and DSSE envelope are tested for shape and payload round trips. This does not claim a named release-gate vendor integration.
