from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import httpx
from click.testing import CliRunner

from catchdev import depcheck, differ, mapper
from catchdev.cli import main
from catchdev.config import Check, Config, load_config
from catchdev.engine import Engine
from catchdev.environment import comparison_validity, fingerprint_environment
from catchdev.gitops import resolve_revisions
from catchdev.models import Observation
from catchdev.runner import _error_for, _in_baseline, _run_pytest, run_tests
from conftest import git


def test_legacy_empty_selection_is_unknown(git_repo):
    result = run_tests(mapper.AffectedTests(), cwd=str(git_repo))
    assert result.no_tests
    from catchdev.report import get_exit_code
    assert get_exit_code(result, []) == 3


def test_legacy_full_suite_pass(git_repo):
    (git_repo / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    result = run_tests(mapper.AffectedTests(), all_tests=True, cwd=str(git_repo), base_ref="HEAD")
    assert result.total_passed == 1
    assert not result.error


def test_legacy_real_new_failure_and_baseline(git_repo):
    (git_repo / "test_value.py").write_text("from pathlib import Path\ndef test_value():\n    assert Path('value.txt').read_text().strip() == 'ok'\n")
    git(git_repo, "add", ".")
    git(git_repo, "commit", "-qm", "add test")
    (git_repo / "value.txt").write_text("broken\n")
    affected = mapper.AffectedTests(test_files=["test_value.py"])
    result = run_tests(affected, cwd=str(git_repo), base_ref="HEAD")
    assert len(result.new_failures) == 1
    assert result.new_failures[0].error_message


def test_legacy_baseline_unavailable_does_not_run(git_repo):
    (git_repo / "test_value.py").write_text("def test_value():\n    assert False\n")
    result = run_tests(mapper.AffectedTests(test_files=["test_value.py"]), cwd=str(git_repo), base_ref="missing")
    assert result.new_failures


def test_legacy_timeout(monkeypatch, tmp_path):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("pytest", 1)
    monkeypatch.setattr(subprocess, "run", timeout)
    statuses, errors, durations, code, raw = _run_pytest(["."], str(tmp_path))
    assert code == -1 and not statuses and "timed out" in raw


def test_legacy_id_and_error_helpers():
    assert _in_baseline("tests/x.py::test_a", {"tests/x.py"})
    assert _in_baseline("tests/x.py", {"tests/x.py::test_a"})
    assert not _in_baseline("tests/y.py", {"tests/x.py"})
    assert _error_for("tests/x.py::TestA::test_a", "FAILED", {"TestA::test_a": "boom"}) == "boom"


class Response:
    def __init__(self, status, data=None):
        self.status_code = status
        self._data = data or {}

    def json(self):
        return self._data


class FakeClient:
    responses = {}

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def get(self, url):
        key = "stats" if "pypistats" in url else "pypi"
        value = self.responses[key]
        if isinstance(value, Exception):
            raise value
        return value


def test_dependency_plugin_real_classification_paths(monkeypatch):
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    FakeClient.responses = {
        "pypi": Response(200, {"releases": {"1": [{"upload_time": now}]}}),
        "stats": Response(200, {"data": {"last_week": 2}}),
    }
    monkeypatch.setattr(depcheck.httpx, "Client", FakeClient)
    risk = depcheck.check_dependencies(["brand-new-package"])[0]
    assert risk.risk_level == "dangerous"
    assert risk.age_days == 0 and risk.weekly_downloads == 2


def test_dependency_plugin_not_found_and_network_infra(monkeypatch):
    FakeClient.responses = {"pypi": Response(404), "stats": Response(500)}
    monkeypatch.setattr(depcheck.httpx, "Client", FakeClient)
    assert depcheck.check_dependencies(["missing"])[0].exists is False
    FakeClient.responses = {"pypi": httpx.HTTPError("offline"), "stats": Response(500)}
    assert depcheck.check_dependencies(["unknown"])[0].exists is None


def test_dependency_plugin_empty_and_bad_time(monkeypatch):
    assert depcheck.check_dependencies([]) == []
    assert depcheck._parse_time("not-a-time") is None


def test_dependency_plugin_in_engine(git_repo, monkeypatch):
    monkeypatch.setattr(depcheck, "check_dependencies", lambda packages: [depcheck.DepRisk(
        package=packages[0], exists=None, risk_level="suspicious", reason="offline")])
    (git_repo / "new.py").write_text("import some_unseen_package\n")
    config = Config(base="main", dependency_check=True)
    result = Engine(git_repo).verify(config)
    assert result.checks[0].check_id == "dependencies"
    assert result.checks[0].states[0].state == "INFRA"
    assert result.exit_code == 2


def test_environment_comparison_modes(git_repo):
    check = Check("x", "process", "true")
    config = Config()
    base = fingerprint_environment("base", git_repo, config, check)
    current = fingerprint_environment("current", git_repo, config, check)
    assert comparison_validity(base, current) == "MATCHED"
    current.python = "different"
    assert comparison_validity(base, current) == "UNCONFIRMED"
    assert comparison_validity(None, current) == "NOT_APPLICABLE"


def test_cli_legacy_no_changes_and_no_tests(git_repo, monkeypatch):
    monkeypatch.chdir(git_repo)
    runner = CliRunner()
    clean = runner.invoke(main, ["--staged", "--skip-deps"])
    assert clean.exit_code == 0
    (git_repo / "notes.md").write_text("changed\n")
    unknown = runner.invoke(main, ["--staged", "--skip-deps"])
    assert unknown.exit_code == 3


def test_quick_mode_falls_back_for_non_python_and_writes_no_cache(git_repo):
    (git_repo / ".catchdev.toml").write_text('''version = 1
[run]
base = "main"
quick = true
[checks.unit]
runner = "junit"
command = "python -m pytest -q --junitxml=x.xml"
report = "x.xml"
''')
    (git_repo / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    git(git_repo, "add", ".")
    git(git_repo, "commit", "-qm", "add pytest")
    (git_repo / "config.json").write_text("{}\n")
    result = Engine(git_repo).verify(load_config(git_repo / ".catchdev.toml"))
    assert result.run["selection"]["fallback_used"]
    assert result.exit_code == 0
    assert not (git_repo / ".catch_cache.json").exists()
