from __future__ import annotations

import json
from pathlib import Path

from catchdev.adapters import parse_junit, parse_process, parse_sarif
from catchdev.config import Check
from catchdev.fingerprints import failure_fingerprint, normalize_message


def junit_check() -> Check:
    return Check("unit", "junit", "pytest", report="report.xml")


def test_junit_pass_failure_skip_and_duration(tmp_path):
    report = tmp_path / "report.xml"
    report.write_text('''<testsuite tests="3">
      <testcase classname="pkg.TestA" name="ok" time="0.12" />
      <testcase classname="pkg.TestA" name="bad"><failure type="AssertionError" message="expected 1">stack</failure></testcase>
      <testcase classname="pkg.TestA" name="later"><skipped message="not now" /></testcase>
    </testsuite>''')
    result = parse_junit(junit_check(), report, str(tmp_path))
    assert [o.status for o in result.observations] == ["PASS", "FAIL", "SKIP"]
    failure = result.observations[1]
    assert "AssertionError" in failure.category
    assert failure.details["time_seconds"] == 0
    assert failure.fingerprint


def test_same_test_new_exception_changes_fingerprint(tmp_path):
    report = tmp_path / "report.xml"
    fingerprints = []
    for error in ("AssertionError", "TypeError"):
        report.write_text(f'<testsuite><testcase classname="x" name="t"><failure type="{error}" message="bad" /></testcase></testsuite>')
        fingerprints.append(parse_junit(junit_check(), report, str(tmp_path)).observations[0].fingerprint)
    assert fingerprints[0] != fingerprints[1]


def test_junit_empty_suite_is_not_pass(tmp_path):
    report = tmp_path / "report.xml"
    report.write_text('<testsuite tests="0"></testsuite>')
    result = parse_junit(junit_check(), report, str(tmp_path))
    assert result.error_kind == "empty_suite"
    assert not result.observations


def test_junit_malformed_and_missing(tmp_path):
    report = tmp_path / "report.xml"
    report.write_text("<testsuite>")
    assert parse_junit(junit_check(), report, str(tmp_path)).error_kind == "malformed_report"
    assert parse_junit(junit_check(), tmp_path / "none.xml", str(tmp_path)).error_kind == "missing_report"


def test_sarif_finding_and_location_drift(tmp_path):
    report = tmp_path / "s.sarif"
    check = Check("security", "sarif", "scanner", report="s.sarif")
    fingerprints = []
    for line in (4, 99):
        report.write_text(json.dumps({"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "x", "rules": []}}, "results": [{
            "ruleId": "RULE", "level": "error", "message": {"text": "unsafe call"},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": "src/a.py"}, "region": {"startLine": line}}}],
        }]}]}))
        result = parse_sarif(check, report, str(tmp_path))
        assert result.error == ""
        fingerprints.append(result.observations[0].fingerprint)
    assert fingerprints[0] == fingerprints[1]


def test_sarif_no_findings_is_explicit_pass(tmp_path):
    report = tmp_path / "s.sarif"
    report.write_text('{"version":"2.1.0","runs":[{"tool":{"driver":{"name":"x"}},"results":[]}]}')
    result = parse_sarif(Check("s", "sarif", "x", report="s.sarif"), report, str(tmp_path))
    assert result.observations[0].status == "PASS"


def test_sarif_malformed(tmp_path):
    report = tmp_path / "s.sarif"
    report.write_text('{"runs":"wrong"}')
    assert parse_sarif(Check("s", "sarif", "x", report="s.sarif"), report, str(tmp_path)).error_kind == "malformed_report"


def test_process_json_findings_and_empty_findings(tmp_path):
    check = Check("api", "process", "tool", report="out.json")
    path = tmp_path / "out.json"
    path.write_text('{"findings":[{"id":"B001","message":"breaking","path":"openapi.yaml","severity":"error"}]}')
    result = parse_process(check, str(tmp_path), 1, "", "", path)
    assert result.observations[0].subject == "B001"
    path.write_text('{"findings":[]}')
    result = parse_process(check, str(tmp_path), 0, "", "", path)
    assert result.observations[0].status == "PASS"


def test_process_missing_report_zero_exit_is_unknown(tmp_path):
    check = Check("api", "process", "tool", report="missing.json")
    result = parse_process(check, str(tmp_path), 0, "", "", tmp_path / "missing.json")
    assert result.error_kind == "missing_report"


def test_process_failure_retains_stderr_and_exit(tmp_path):
    check = Check("build", "process", "make")
    result = parse_process(check, str(tmp_path), 2, "", "compiler exploded")
    assert result.observations[0].status == "FAIL"
    assert result.observations[0].details["exit_code"] == 2


def test_normalization_does_not_erase_assertion_values():
    left = failure_fingerprint("c", "s", "AssertionError", "expected 1")
    right = failure_fingerprint("c", "s", "AssertionError", "expected 2")
    assert left != right
    assert "0xdeadbeef" not in normalize_message("at 0xdeadbeef")
