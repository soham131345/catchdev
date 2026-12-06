from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from catchdev.config import Config, Check, ExceptionRule, Policy, load_config
from catchdev.engine import Engine, evaluate_policy
from catchdev.gitops import Revisions
from catchdev.models import Attempt, Observation, StateRecord
from conftest import git


def run(repo: Path, *args: str):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).parents[1] / "src")
    return subprocess.run([os.sys.executable, "-m", "catchdev.cli", *args], cwd=repo,
                          env=env, text=True, capture_output=True)


def evidence(repo: Path):
    return Engine(repo).verify(load_config(repo / ".catchdev.toml"))


def states(result):
    return {s.state for c in result.checks for s in c.states}


def test_real_new_failure_is_new_and_exit_one(git_repo):
    (git_repo / "value.txt").write_text("broken\n")
    result = evidence(git_repo)
    assert result.verdict == "FAIL"
    assert result.exit_code == 1
    assert states(result) == {"NEW"}
    assert result.checks[0].comparison_validity == "MATCHED"
    assert len(result.checks[0].attempts) == 2


def test_real_pre_existing_failure_is_allowed(git_repo):
    (git_repo / "value.txt").write_text("broken\n")
    git(git_repo, "add", ".")
    git(git_repo, "commit", "-qm", "break base")
    (git_repo / "other.txt").write_text("unrelated\n")
    result = evidence(git_repo)
    assert result.verdict == "PASS"
    assert states(result) == {"PRE_EXISTING"}


def test_real_resolved_failure_is_allowed(git_repo):
    (git_repo / "value.txt").write_text("broken\n")
    git(git_repo, "add", ".")
    git(git_repo, "commit", "-qm", "break base")
    (git_repo / "value.txt").write_text("ok\n")
    result = evidence(git_repo)
    assert result.verdict == "PASS"
    assert states(result) == {"RESOLVED"}


def test_same_id_changed_failure_is_changed(git_repo):
    (git_repo / "check.py").write_text('''import xml.etree.ElementTree as ET
from pathlib import Path
kind = "AssertionError" if Path("value.txt").read_text().strip() == "ok" else "TypeError"
root = ET.Element("testsuite", tests="1")
case = ET.SubElement(root, "testcase", classname="suite", name="same")
ET.SubElement(case, "failure", type=kind, message=kind)
ET.ElementTree(root).write("result.xml")
raise SystemExit(1)
''')
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.unit]
runner = "junit"
command = "python3 check.py"
report = "result.xml"
''')
    git(git_repo, "add", ".")
    git(git_repo, "commit", "-qm", "assertion base")
    (git_repo / "value.txt").write_text("broken\n")
    result = evidence(git_repo)
    assert states(result) == {"CHANGED"}
    assert result.exit_code == 1


def test_timeout_is_infra_and_never_pass(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.slow]
runner = "process"
command = 'python -c "import time; time.sleep(5)"'
timeout = 1
''')
    result = evidence(git_repo)
    assert result.verdict == "ERROR"
    assert result.exit_code == 2
    assert states(result) == {"INFRA"}
    assert any(a.timed_out for a in result.checks[0].attempts)


def test_setup_failure_is_infra(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
install = "python3 -c 'import sys; sys.exit(7)'"
[checks.unit]
runner = "process"
command = "true"
''')
    result = evidence(git_repo)
    assert states(result) == {"INFRA"}
    assert result.exit_code == 2


def test_missing_report_and_malformed_report_are_unknown(git_repo, tmp_path):
    for content in ("", "<testsuite>"):
        (git_repo / "check.py").write_text(f"from pathlib import Path\nPath('x.xml').write_text({content!r})\n")
        (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.unit]
runner = "junit"
command = "python3 check.py"
report = "x.xml"
''')
        result = evidence(git_repo)
        assert states(result) == {"UNKNOWN"}
        assert result.exit_code == 3


def test_empty_junit_suite_is_unknown(git_repo):
    (git_repo / "check.py").write_text("from pathlib import Path\nPath('x.xml').write_text('<testsuite tests=\"0\" />')\n")
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.unit]
runner = "junit"
command = "python3 check.py"
report = "x.xml"
''')
    result = evidence(git_repo)
    assert states(result) == {"UNKNOWN"}
    assert result.exit_code == 3


def test_current_only_failure_is_not_called_new(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.migrations]
runner = "process"
command = "python3 -c 'raise SystemExit(1)'"
mode = "current-only"
''')
    result = evidence(git_repo)
    assert states(result) == {"UNKNOWN"}
    assert result.checks[0].comparison_validity == "NOT_APPLICABLE"
    assert len(result.checks[0].attempts) == 1


def test_path_scope_not_applicable_is_explicit(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.frontend]
runner = "process"
command = "exit 1"
paths = ["web/**"]
''')
    result = evidence(git_repo)
    assert states(result) == {"NOT_APPLICABLE"}
    assert result.exit_code == 0


def test_retry_flake_preserves_all_attempts(git_repo):
    (git_repo / "check.py").write_text('''from pathlib import Path
if Path("value.txt").read_text().strip() == "ok":
    raise SystemExit(0)
marker = Path("attempted")
if marker.exists():
    raise SystemExit(0)
marker.write_text("failed once")
raise SystemExit(1)
''')
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.flake]
runner = "process"
command = "python3 check.py"
retries = 1
''')
    (git_repo / "value.txt").write_text("broken\n")
    result = evidence(git_repo)
    assert states(result) == {"FLAKY"}
    assert result.exit_code == 3
    currents = [a for a in result.checks[0].attempts if a.side == "current"]
    assert len(currents) == 2
    assert currents[0].exit_code == 1 and currents[1].exit_code == 0


def test_unconfirmed_environment_downgrades_attribution():
    check = Check("unit", "junit", "pytest")
    old = Observation("t", "PASS", "old")
    new = Observation("t", "FAIL", "new", "bad")
    base = Attempt("base", 1, "x", "", "", 0, 0, observations=[old])
    current = Attempt("current", 1, "x", "", "", 0, 1, observations=[new])
    from catchdev.engine import classify
    state = classify(check, base, [current], "UNCONFIRMED")[0]
    assert state.state == "UNKNOWN"
    assert "not comparable" in state.reason


def revisions():
    return Revisions("main", "a" * 40, "b" * 40, "a" * 40, False, [], "tree:x")


def test_exception_binding_and_expiry():
    state = StateRecord("s", "NEW", "unit", "fnv0:abc")
    config = Config(policy=Policy(exception_states=["NEW"], exceptions=[ExceptionRule(
        check="unit", fingerprint="fnv0:*", revision="b*", reason="accepted",
        approver="owner", expires="2099-01-01")]))
    decision = evaluate_policy([state], config, revisions())
    assert decision.exit_code == 0
    assert state.exception["approver"] == "owner"
    config.policy.exceptions[0].expires = "2000-01-01"
    assert evaluate_policy([StateRecord("s", "NEW", "unit", "fnv0:abc")], config, revisions()).exit_code == 4


def test_exit_priority_infra_over_unknown_over_exception():
    config = Config(policy=Policy(exception_states=["NEW"]))
    records = [StateRecord("a", "NEW", "c"), StateRecord("b", "UNKNOWN", "c")]
    assert evaluate_policy(records, config, revisions()).exit_code == 3
    records.append(StateRecord("c", "INFRA", "c"))
    assert evaluate_policy(records, config, revisions()).exit_code == 2


def test_redaction_of_declared_secret(git_repo, monkeypatch):
    monkeypatch.setenv("CATCH_TEST_SECRET", "very-secret-value")
    (git_repo / "check.py").write_text('import os; print(os.environ["CATCH_TEST_SECRET"])')
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
env = ["CATCH_TEST_SECRET"]
[checks.output]
runner = "process"
command = "python3 check.py"
''')
    result = Engine(git_repo, redact_logs=True).verify(load_config(git_repo / ".catchdev.toml"))
    logs = [(git_repo / ".catchdev" / attempt.stdout_artifact).read_text()
            for attempt in result.checks[0].attempts]
    assert all("very-secret-value" not in log for log in logs)
    assert any("<redacted>" in log for log in logs)
    assert "very-secret-value" not in json.dumps(result.to_dict())


def test_nonzero_empty_sarif_is_unknown_not_pass(git_repo):
    (git_repo / "check.py").write_text('''import json
from pathlib import Path
Path("s.sarif").write_text(json.dumps({"version":"2.1.0","runs":[{"tool":{"driver":{"name":"x"}},"results":[]}]}))
raise SystemExit(2)
''')
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.security]
runner = "sarif"
command = "python3 check.py"
report = "s.sarif"
''')
    result = evidence(git_repo)
    assert states(result) == {"UNKNOWN"}
    assert result.exit_code == 3


def test_shell_command_not_found_is_infra(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.missing]
runner = "process"
command = "catchdev-command-that-does-not-exist-anywhere"
''')
    result = evidence(git_repo)
    assert states(result) == {"INFRA"}
    assert result.exit_code == 2


def test_braces_in_commands_are_not_template_errors(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.braces]
runner = "process"
command = "python3 -c 'print({\\\"ok\\\": 1})'"
''')
    result = evidence(git_repo)
    assert result.verdict == "PASS"


def test_latest_retry_error_cannot_be_hidden_by_first_observation(git_repo):
    (git_repo / "check.py").write_text('''from pathlib import Path
if Path("value.txt").read_text().strip() == "ok":
    raise SystemExit(0)
marker = Path("attempted")
if marker.exists():
    raise SystemExit(127)
marker.write_text("failed once")
raise SystemExit(1)
''')
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.retry]
runner = "process"
command = "python3 check.py"
retries = 1
''')
    (git_repo / "value.txt").write_text("broken\n")
    result = evidence(git_repo)
    assert states(result) == {"INFRA"}
    assert result.exit_code == 2


def test_empty_sarif_is_pass_without_phantom_subject(git_repo):
    (git_repo / "check.py").write_text('''import json
from pathlib import Path
introduced = Path("value.txt").read_text().strip() != "ok"
results = [] if not introduced else [{
    "ruleId": "RULE", "message": {"text": "introduced finding"}
}]
Path("result.sarif").write_text(json.dumps({
    "version": "2.1.0", "runs": [{"tool": {"driver": {"name": "demo"}}, "results": results}]
}))
raise SystemExit(1 if introduced else 0)
''')
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
[checks.security]
runner = "sarif"
command = "python3 check.py"
report = "result.sarif"
''')
    git(git_repo, "add", ".")
    git(git_repo, "commit", "-qm", "add SARIF check")
    clean = evidence(git_repo)
    assert states(clean) == {"PASS"}
    assert clean.exit_code == 0
    (git_repo / "value.txt").write_text("changed\n")
    changed = evidence(git_repo)
    assert states(changed) == {"NEW"}, changed.checks[0].states
    assert changed.exit_code == 1
