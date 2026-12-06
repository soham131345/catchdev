# CatchDev demos

## Differential multi-check demo (no network)

Run from the CatchDev checkout after `pip install -e .`:

```bash
python demo/differential_demo.py
```

The script creates a temporary Git repository. Its base has one inherited unit failure. Current adds one unit failure and one SARIF security finding. CatchDev executes actual base/current snapshots and is expected to return exit `1`.

```bash
python demo/differential_demo.py --output /tmp/catchdev-demo
cd /tmp/catchdev-demo
catch validate catch-evidence.json
catch explain catch-evidence.json
```

The generated `catch-evidence.json`, `catch-report.md`, and `.catchdev/logs/` contain the complete evidence.

## Legacy Flask regression demo

Flask 3.1.0 shipped `SECRET_KEY_FALLBACKS` rotation with fallback keys in the wrong order. Commit [`fb541598`](https://github.com/pallets/flask/commit/fb54159861708558b5f5658ebdc14709d984361c) fixed it and added a regression test. The original CatchDev workflow stages that test on the preceding commit, selects affected tests, and compares failures against the pre-diff baseline.

```bash
git clone https://github.com/pallets/flask.git && cd flask
git checkout fb541598~1
git show fb541598:tests/test_basic.py > tests/test_basic.py
pip install -e . "pytest==8.3.5"
git add -A
catch --staged --skip-deps  # expected exit 1
```

Sanity check: `git checkout fb541598` and the same test passes.

## Terminal GIF

`demo.gif` is a 1200×760 terminal-style animation of the v0.2 differential workflow: inherited and new unit failures, a new SARIF finding, policy failure, and offline evidence validation. It is rendered from text with Pillow, not a recording of a terminal session.

Regenerate it from the repository root:

```bash
python -m pip install Pillow
python demo/generate_terminal_gif.py
```

The generator overwrites `demo/demo.gif`. Edit the `SCRIPT` entries in `demo/generate_terminal_gif.py` to change the narration or timing. The repository README embeds this GIF.

## Zero-cost bounded agent repair

```bash
python demo/agent_repair_demo.py
```

The demo creates a disposable repository, generates an agent request package, rejects a forbidden policy edit, applies a scoped proposal, and prints before FAIL 1 and after PASS 0 evidence. It uses no model API.
