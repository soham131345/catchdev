from __future__ import annotations

from pathlib import Path

import pytest

from catchdev.config import ConfigError, load_config, ordered_checks


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / ".catchdev.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_default_config_has_no_implicit_checks(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = load_config()
    assert config.checks == []
    assert config.base == "origin/main"


def test_full_manifest(tmp_path):
    path = write(tmp_path, '''
version = 1
[run]
base = "main"
dependencies = "same-deps"
env = ["DATABASE_URL"]
[checks.unit]
runner = "junit"
command = "pytest --junitxml=x.xml {targets}"
report = "x.xml"
retries = 2
paths = ["src/**", "tests/**"]
[checks.security]
runner = "sarif"
command = "semgrep --sarif --output=s.sarif ."
report = "s.sarif"
needs = ["unit"]
mode = "current-only"
[policy]
allow = ["PASS", "SKIPPED"]
exception_states = ["NEW"]
[[policy.exceptions]]
check = "security"
fingerprint = "sarif:*"
reason = "accepted"
approver = "security@example.com"
expires = "2099-01-01"
''')
    config = load_config(path)
    assert config.dependency_mode == "same-deps"
    assert [c.check_id for c in ordered_checks(config.checks)] == ["unit", "security"]
    assert config.policy.exceptions[0].approver == "security@example.com"


@pytest.mark.parametrize("body", [
    'version = 2',
    'version = 1\n[run]\nunknown = "allow"',
    'version = 1\n[run]\ndependencies = "random"',
    'version = 1\n[checks.x]\nrunner = "junit"\ncommand = "pytest"',
    'version = 1\n[checks.x]\nrunner = "bad"\ncommand = "true"',
    'version = 1\n[checks.x]\ncommand = ""',
    'version = 1\n[checks.x]\ncommand = "true"\ntimeout = 0',
    'version = 1\n[checks.x]\ncommand = "true"\nretries = 99',
    'version = 1\n[checks.x]\ncommand = "true"\nneeds = ["missing"]',
    'version = 1\n[policy]\nallow = ["SOMETIMES"]',
])
def test_invalid_manifests_fail_closed(tmp_path, body):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, body))


def test_missing_explicit_config_is_error(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "custom.toml")


def test_cycles_rejected(tmp_path):
    config = load_config(write(tmp_path, '''
version = 1
[checks.a]
command = "true"
needs = ["b"]
[checks.b]
command = "true"
needs = ["a"]
'''))
    with pytest.raises(ConfigError, match="cycle"):
        ordered_checks(config.checks)


def test_exception_requires_ownership_and_expiry(tmp_path):
    with pytest.raises(ConfigError, match="approver"):
        load_config(write(tmp_path, '''
version = 1
[checks.a]
command = "true"
[[policy.exceptions]]
check = "a"
reason = "accepted"
'''))
