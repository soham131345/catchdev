"""Built-in process, JUnit XML, SARIF 2.1.0, and generic JSON adapters."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .config import Check
from .fingerprints import failure_fingerprint, normalize_message
from .models import Observation, ObservationStatus, ParseResult

CAPABILITIES = {
    "process": {"supports_base_run": True, "supports_current_only": True, "supports_fingerprint": True, "supports_numeric_delta": False},
    "junit": {"supports_base_run": True, "supports_current_only": True, "supports_fingerprint": True, "supports_numeric_delta": False},
    "sarif": {"supports_base_run": True, "supports_current_only": True, "supports_fingerprint": True, "supports_numeric_delta": False},
}


def _passed(check: Check, message: str = "command completed successfully") -> list[Observation]:
    return [Observation(check.check_id, ObservationStatus.PASS.value,
                        failure_fingerprint(check.check_id, check.check_id, "pass", ""), message)]


def _failed(check: Check, message: str, cwd: str, exit_code: int | None) -> list[Observation]:
    category = "process.exit"
    subject = check.check_id
    return [Observation(subject, ObservationStatus.FAIL.value,
                        failure_fingerprint(check.check_id, subject, category, message, cwd=cwd),
                        normalize_message(message, cwd)[:2000], category, details={"exit_code": exit_code})]


def parse_process(check: Check, cwd: str, exit_code: int | None, stdout: str,
                  stderr: str, report_path: Path | None = None) -> ParseResult:
    if report_path is not None:
        if not report_path.is_file():
            if exit_code == 0:
                return ParseResult(error=f"report was not created: {check.report}", error_kind="missing_report")
        else:
            try:
                data = json.loads(report_path.read_text(encoding="utf-8"))
                observations = _json_observations(check, data, cwd)
                if exit_code not in (None, 0) and not any(o.status == ObservationStatus.FAIL.value for o in observations):
                    return ParseResult(error=f"command exited {exit_code} but its JSON report contains no failing observations",
                                       error_kind="command_without_failure", observations=observations)
                return ParseResult(observations=observations)
            except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
                return ParseResult(error=f"invalid JSON report: {exc}", error_kind="malformed_report")
    if exit_code == 0:
        return ParseResult(observations=_passed(check))
    return ParseResult(observations=_failed(check, stderr.strip() or stdout.strip() or f"exit code {exit_code}", cwd, exit_code))


def _json_observations(check: Check, data: Any, cwd: str) -> list[Observation]:
    if isinstance(data, dict):
        items = data.get("findings", data.get("results", data.get("observations")))
        if items is None and "status" in data:
            items = [data]
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError("JSON report must be an array or contain findings/results/observations")
    if not isinstance(items, list):
        raise ValueError("findings/results/observations must be an array")
    observations: list[Observation] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"finding {index} is not an object")
        subject = str(item.get("subject", item.get("id", item.get("name", item.get("ruleId", f"finding-{index}")))))
        raw_status = str(item.get("status", "FAIL")).upper()
        status = ObservationStatus.PASS.value if raw_status in {"PASS", "PASSED", "OK", "SUCCESS"} else ObservationStatus.SKIP.value if raw_status in {"SKIP", "SKIPPED"} else ObservationStatus.FAIL.value
        message = str(item.get("message", item.get("description", "")))
        category = str(item.get("category", item.get("type", "finding")))
        location = str(item.get("location", item.get("path", "")))
        observations.append(Observation(subject, status,
            failure_fingerprint(check.check_id, subject, category, message, location, cwd),
            normalize_message(message, cwd)[:2000], category, location,
            str(item.get("severity", "")), {"source_index": index}))
    if not observations:
        observations = _passed(check, "JSON report contained no findings")
    return observations


def parse_junit(check: Check, report_path: Path, cwd: str) -> ParseResult:
    if not report_path.is_file():
        return ParseResult(error=f"JUnit report was not created: {check.report}", error_kind="missing_report")
    try:
        root = ET.parse(report_path).getroot()
    except (ET.ParseError, OSError) as exc:
        return ParseResult(error=f"malformed JUnit XML: {exc}", error_kind="malformed_report")
    if root.tag != "testsuite" and root.tag != "testsuites" and root.find(".//testsuite") is None:
        return ParseResult(error="malformed JUnit XML: no testsuite element", error_kind="malformed_report")
    cases = root.findall(".//testcase")
    if root.tag == "testsuite" and root.find("testcase") is not None:
        cases = root.findall("testcase") + root.findall(".//testsuite//testcase")
    if not cases:
        declared = sum(int(float(suite.get("tests", "0") or 0)) for suite in ([root] if root.tag == "testsuite" else root.findall(".//testsuite")))
        if declared:
            return ParseResult(error="JUnit report declares tests but contains no testcase elements", error_kind="malformed_report")
        return ParseResult(error="JUnit report contains zero tests; an empty suite is not a pass", error_kind="empty_suite")
    observations: list[Observation] = []
    for index, case in enumerate(cases):
        name = case.get("name", f"unnamed-{index}")
        classname = case.get("classname", "")
        file_name = case.get("file", "")
        subject = f"{classname}.{name}" if classname else name
        if file_name and not classname:
            subject = f"{file_name}::{name}"
        skipped = case.find("skipped")
        failures = case.findall("failure")
        errors = case.find("error")
        if skipped is not None:
            observations.append(Observation(subject, ObservationStatus.SKIP.value,
                failure_fingerprint(check.check_id, subject, "skip", skipped.get("message", ""), cwd=cwd),
                skipped.get("message", "skipped"), "skip", file_name))
            continue
        problem = errors[0] if errors else failures[0] if failures else None
        if problem is None:
            status = ObservationStatus.PASS.value
            category, message = "pass", ""
        else:
            status = ObservationStatus.FAIL.value
            category = "test.error" if errors else "test.failure"
            exception_type = problem.get("type", "")
            if exception_type:
                category += ":" + exception_type
            message = problem.get("message", "") or (problem.text or "") or status
        location = file_name
        observations.append(Observation(subject, status,
            failure_fingerprint(check.check_id, subject, category, message, location, cwd),
            normalize_message(message, cwd)[:2000], category, location,
            details={"time_seconds": _safe_float(case.get("time"))}))
    return ParseResult(observations=observations)


def _safe_float(value: str | None) -> float:
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def parse_sarif(check: Check, report_path: Path, cwd: str) -> ParseResult:
    if not report_path.is_file():
        return ParseResult(error=f"SARIF report was not created: {check.report}", error_kind="missing_report")
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return ParseResult(error=f"malformed SARIF: {exc}", error_kind="malformed_report")
    if not isinstance(data, dict) or not isinstance(data.get("runs"), list):
        return ParseResult(error="malformed SARIF: runs array is required", error_kind="malformed_report")
    observations: list[Observation] = []
    for run_index, run in enumerate(data["runs"]):
        if not isinstance(run, dict) or not isinstance(run.get("results", []), list):
            return ParseResult(error=f"malformed SARIF run {run_index}", error_kind="malformed_report")
        rules = run.get("tool", {}).get("driver", {}).get("rules", [])
        rule_names = {r.get("id"): r for r in rules if isinstance(r, dict) and r.get("id")}
        for result_index, result in enumerate(run.get("results", [])):
            if not isinstance(result, dict):
                return ParseResult(error="malformed SARIF result", error_kind="malformed_report")
            rule = str(result.get("ruleId", f"run-{run_index}-result-{result_index}"))
            subject = rule
            message_obj = result.get("message", {})
            message = message_obj.get("text", "") if isinstance(message_obj, dict) else str(message_obj)
            locations = result.get("locations", [])
            uri = ""
            if locations and isinstance(locations[0], dict):
                physical = locations[0].get("physicalLocation", {})
                uri = physical.get("artifactLocation", {}).get("uri", "")
            if uri:
                subject = f"{rule}:{uri}"
            supplied = result.get("partialFingerprints", {})
            fingerprint_seed = next((str(v) for v in supplied.values() if v), "")
            fingerprint = "sarif:" + fingerprint_seed if fingerprint_seed else failure_fingerprint(
                check.check_id, subject, rule, message, uri, cwd)
            level = str(result.get("level", rule_names.get(result.get("ruleId"), {}).get("defaultConfiguration", {}).get("level", "warning")))
            observations.append(Observation(subject, ObservationStatus.FAIL.value, fingerprint,
                normalize_message(message, cwd)[:2000], rule, uri, level,
                {"run_index": run_index, "result_index": result_index}))
    if not observations:
        observations = _passed(check, "SARIF report contained no findings")
    return ParseResult(observations=observations)


def parse_attempt(check: Check, cwd: str, exit_code: int | None, stdout: str,
                  stderr: str, report_path: Path | None) -> ParseResult:
    if check.runner == "process":
        return parse_process(check, cwd, exit_code, stdout, stderr, report_path)
    if exit_code is not None and exit_code < 0:
        return ParseResult(error="process did not produce a usable result", error_kind="infrastructure")
    if check.runner == "junit":
        result = parse_junit(check, report_path or Path(cwd) / check.report, cwd)
    elif check.runner == "sarif":
        result = parse_sarif(check, report_path or Path(cwd) / check.report, cwd)
    else:
        return ParseResult(error=f"unsupported runner: {check.runner}", error_kind="configuration")
    if exit_code not in (None, 0) and not result.error and not any(
            o.status == ObservationStatus.FAIL.value for o in result.observations):
        # Some scanners return nonzero on findings; that is valid only when the
        # report actually contains findings. A nonzero empty/pass report is unknown.
        result.error = f"command exited {exit_code} but its report contains no failing observations"
        result.error_kind = "command_without_failure"
    return result
