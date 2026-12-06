#!/usr/bin/env python3
"""Create a reproducible, no-network CatchDev demo repository and run it."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CHECKS = r'''import json
import xml.etree.ElementTree as ET
from pathlib import Path

scenario = json.loads(Path("scenario.json").read_text())
root = ET.Element("testsuite", tests="2")
for name, failed in (("inherited", True), ("introduced", scenario["new_test_failure"])):
    case = ET.SubElement(root, "testcase", classname="demo", name=name)
    if failed:
        ET.SubElement(case, "failure", type="AssertionError", message="same inherited assertion" if name == "inherited" else "new regression")
ET.ElementTree(root).write("unit.xml")
results = []
if scenario["new_security_finding"]:
    results.append({"ruleId":"DEMO001","level":"error","message":{"text":"unsafe demo operation"},
        "locations":[{"physicalLocation":{"artifactLocation":{"uri":"app.py"}}}]})
Path("security.sarif").write_text(json.dumps({"version":"2.1.0","runs":[{"tool":{"driver":{"name":"demo"}},"results":results}]}))
raise SystemExit(1 if scenario["new_test_failure"] or scenario["new_security_finding"] else 0)
'''

MANIFEST = '''version = 1
[run]
base = "main"
[checks.unit]
runner = "junit"
command = "python3 checks.py"
report = "unit.xml"
[checks.security]
runner = "sarif"
command = "python3 checks.py"
report = "security.sarif"
[policy]
allow = ["PASS", "PRE_EXISTING", "RESOLVED", "NOT_APPLICABLE"]
'''


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Keep the demo repository and evidence here")
    args = parser.parse_args()
    temporary = None
    if args.output:
        repo = args.output.resolve()
        if repo.exists():
            print(f"Refusing to replace existing directory: {repo}", file=sys.stderr)
            return 2
        repo.mkdir(parents=True)
    else:
        temporary = tempfile.TemporaryDirectory(prefix="catchdev-demo-")
        repo = Path(temporary.name) / "repository"
        repo.mkdir()
    try:
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.email", "demo@catchdev.invalid")
        git(repo, "config", "user.name", "CatchDev Demo")
        (repo / "checks.py").write_text(CHECKS)
        (repo / ".catchdev.toml").write_text(MANIFEST)
        (repo / "scenario.json").write_text(json.dumps({"new_test_failure": False, "new_security_finding": False}))
        (repo / "app.py").write_text("print('demo')\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "base with inherited failure")
        (repo / "scenario.json").write_text(json.dumps({"new_test_failure": True, "new_security_finding": True}))
        print("Base: one inherited unit failure. Current: one new unit failure and one new SARIF finding.\n")
        command = [sys.executable, "-m", "catchdev.cli", "verify", "--base", "main"]
        completed = subprocess.run(command, cwd=repo, env=dict(os.environ))
        print(f"\nDemo exit: {completed.returncode} (expected 1)")
        evidence_exists = (repo / "catch-evidence.json").is_file()
        if completed.returncode == 1 and not evidence_exists:
            print("Demo failed: CatchDev exited 1 without producing evidence.", file=sys.stderr)
        print("Evidence: catch-evidence.json; report: catch-report.md; raw logs: .catchdev/logs/")
        if args.output:
            print(f"Repository retained at {repo}")
        return 0 if completed.returncode == 1 and evidence_exists else 2
    finally:
        if temporary:
            temporary.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
