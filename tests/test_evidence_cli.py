from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from catchdev.cli import main
from catchdev.engine import Engine
from catchdev.config import load_config
from catchdev.evidence import EvidenceError, read_evidence, replay_policy, write_evidence
from catchdev.output import render_markdown


def make_evidence(repo: Path):
    return Engine(repo).verify(load_config(repo / ".catchdev.toml"))


def test_evidence_round_trip_schema_digest_and_replay(git_repo, tmp_path):
    result = make_evidence(git_repo)
    path = write_evidence(result, tmp_path / "evidence.json")
    loaded = read_evidence(path)
    assert loaded["schema_version"] == "catchdev.evidence.v0"
    assert replay_policy(loaded)["verdict"] == result.verdict
    markdown = render_markdown(result)
    assert "unsigned execution evidence" in markdown
    assert "catchdev-report" in markdown


def test_tamper_detection(git_repo, tmp_path):
    path = write_evidence(make_evidence(git_repo), tmp_path / "evidence.json")
    data = json.loads(path.read_text())
    data["repository"]["name"] = "tampered-repository"
    path.write_text(json.dumps(data))
    try:
        read_evidence(path)
        assert False, "tampered evidence accepted"
    except EvidenceError as exc:
        assert "digest mismatch" in str(exc)


def test_cli_verify_validate_explain_and_replay(git_repo):
    (git_repo / "value.txt").write_text("broken\n")
    runner = CliRunner()
    verified = runner.invoke(main, ["verify", "--repo", str(git_repo),
        "--output-json", str(git_repo / "evidence.json"),
        "--output-md", str(git_repo / "report.md")])
    assert verified.exit_code == 1, verified.output
    assert (git_repo / "report.md").exists()
    validated = runner.invoke(main, ["validate", str(git_repo / "evidence.json")])
    assert validated.exit_code == 0, validated.output
    explained = runner.invoke(main, ["explain", str(git_repo / "evidence.json")])
    assert "NEW" in explained.output
    replayed = runner.invoke(main, ["replay", str(git_repo / "evidence.json")])
    assert replayed.exit_code == 1
    assert json.loads(replayed.output)["verdict"] == "FAIL"


def test_cli_list_and_init(git_repo):
    runner = CliRunner()
    listed = runner.invoke(main, ["list-checks", "--config", str(git_repo / ".catchdev.toml")])
    assert listed.exit_code == 0
    assert "behavior" in listed.output
    with runner.isolated_filesystem():
        created = runner.invoke(main, ["init"])
        assert created.exit_code == 0
        assert Path(".catchdev.toml").exists()
        duplicate = runner.invoke(main, ["init"])
        assert duplicate.exit_code != 0


def test_cli_missing_base_is_execution_error(git_repo):
    runner = CliRunner()
    result = runner.invoke(main, ["verify", "--repo", str(git_repo), "--base", "does-not-exist",
                                  "--output-json", "", "--output-md", ""])
    assert result.exit_code == 2
    assert "could not verify" in result.output


def test_cli_no_checks_is_execution_error(tmp_path):
    runner = CliRunner()
    result = runner.invoke(main, ["verify", "--repo", str(tmp_path)])
    assert result.exit_code == 2
    assert "no checks configured" in result.output
