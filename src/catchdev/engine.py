"""Deterministic base/current execution, classification, and policy enforcement."""
from __future__ import annotations

import fnmatch
import os
import re
import shlex
import signal
import subprocess
import sys
import uuid
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable

from . import __version__, depcheck, differ, mapper
from .adapters import CAPABILITIES, parse_attempt
from .config import Check, Config, ConfigError, ExceptionRule, ordered_checks
from .environment import comparison_validity, fingerprint_environment
from .fingerprints import digest_json, sha256_text
from .gitops import GitError, Revisions, Snapshots, create_snapshots, resolve_revisions
from .models import (Attempt, CheckResult, EnvironmentFingerprint, Evidence, Observation,
                     ObservationStatus, Outcome, ParseResult, PolicyDecision, StateRecord, Verdict)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _redact(text: str, names: Iterable[str]) -> str:
    result = text
    for name in names:
        value = os.environ.get(name, "")
        if len(value) >= 4:
            result = result.replace(value, "<redacted>")
    return result


class Engine:
    def __init__(self, repository: str | Path = ".", artifact_root: str | Path = ".catchdev",
                 redact_logs: bool = False, quick: bool = False) -> None:
        self.repository = Path(repository).resolve()
        self.artifact_root = Path(artifact_root)
        if not self.artifact_root.is_absolute():
            self.artifact_root = self.repository / self.artifact_root
        self.redact_logs = redact_logs
        self.quick = quick
        self.run_id = uuid.uuid4().hex
        self.log_dir = self.artifact_root / "logs" / self.run_id
        self.log_dir.mkdir(parents=True, exist_ok=True)

    def verify(self, config: Config, base_override: str | None = None,
               dependency_check: bool | None = None) -> Evidence:
        if not config.checks and not (dependency_check if dependency_check is not None else config.dependency_check):
            raise ConfigError("no checks configured; create .catchdev.toml or use the legacy `catch` command")
        revisions = resolve_revisions(self.repository, base_override or config.base)
        snapshots = create_snapshots(self.repository, revisions, config.dependency_mode, config.lockfiles)
        results: list[CheckResult] = []
        environments: dict[str, EnvironmentFingerprint] = {}
        selection: dict[str, object] = {"enabled": self.quick or config.quick, "fallback": "full-suite"}
        try:
            for check in ordered_checks(config.checks):
                command = check.command
                if self.quick or config.quick:
                    command, selection = self._quick_command(check, revisions, selection)
                effective = Check(**{**check.__dict__, "command": command})
                result = self._run_check(effective, config, snapshots)
                results.append(result)
                for attempt in result.attempts:
                    if attempt.environment:
                        environments[attempt.side] = attempt.environment
            use_deps = config.dependency_check if dependency_check is None else dependency_check
            if use_deps:
                results.append(self._dependency_check(revisions, config))
        finally:
            snapshots.cleanup(self.repository)
        states = [state for result in results for state in result.states]
        policy = evaluate_policy(states, config, revisions)
        evidence = Evidence(
            schema="https://catchdev.dev/schemas/evidence-v0.json", schema_version="catchdev.evidence.v0",
            run_id=self.run_id, created_at=utc_now(), catchdev_version=__version__, adapter_api_version=0,
            repository={"name": self.repository.name, "remote": _remote(self.repository)},
            revisions=revisions.__dict__, run={"config": config.source, "dependency_mode": config.dependency_mode,
                "redact_logs": self.redact_logs, "selection": selection, "unsigned": True,
                "config_sha256": sha256_text(Path(config.source).read_text(encoding="utf-8")) if Path(config.source).is_file() else digest_json(config.source),
                "policy_exceptions": [asdict(rule) for rule in config.policy.exceptions]},
            environments=environments, checks=results, policy=policy,
            verdict=policy.verdict, exit_code=policy.exit_code,
        )
        evidence.evidence_digest = "sha256:" + digest_json({k: v for k, v in evidence.to_dict().items() if k != "evidence_digest"})
        return evidence

    def _quick_command(self, check: Check, revisions: Revisions,
                       selection: dict[str, object]) -> tuple[str, dict[str, object]]:
        if check.runner != "junit" or "pytest" not in check.command:
            return check.command, selection
        unsafe = [p for p in revisions.changed_files if not p.endswith(".py")]
        diff = differ.get_diff(commit=revisions.merge_base, cwd=str(self.repository))
        affected = mapper.find_affected_tests(diff, root=str(self.repository), write_cache=False)
        targets = sorted(set(affected.test_functions + [f for f in affected.test_files
                         if not any(t.startswith(f + "::") for t in affected.test_functions)]))
        selection.update({"affected_tests": targets, "reasons": affected.reasons})
        if unsafe or not targets:
            selection["fallback_used"] = True
            return check.command, selection
        quoted = " ".join(shlex.quote(target) for target in targets)
        if "{targets}" in check.command:
            return check.command.replace("{targets}", quoted), selection
        return check.command + " " + quoted, selection

    def _run_check(self, check: Check, config: Config, snapshots: Snapshots) -> CheckResult:
        capabilities = dict(CAPABILITIES[check.runner])
        capabilities["supports_base_run"] = check.mode == "differential"
        capabilities["supports_current_only"] = check.mode != "differential"
        result = CheckResult(check.check_id, check.runner, check.mode, check.command, capabilities)
        if check.paths and not any(fnmatch.fnmatch(path, pattern) for path in snapshots.revisions.changed_files for pattern in check.paths):
            result.applicability = "NOT_APPLICABLE"
            result.comparison_validity = "NOT_APPLICABLE"
            result.states = [StateRecord(check.check_id, Outcome.NOT_APPLICABLE.value, check.check_id,
                                         reason="no changed file matched the check's path scope")]
            return result
        for side, cwd in (("base", snapshots.base), ("current", snapshots.current)):
            if side == "base" and check.mode != "differential":
                continue
            setup = self._setup(check, config, snapshots, side, cwd)
            result.setup[side].extend(setup)
            if any(a.error for a in setup):
                result.error = f"{side} setup failed"
                result.states = [StateRecord(check.check_id, Outcome.INFRA.value, check.check_id,
                                             reason=result.error)]
                return result
            attempt = self._execute(check, config, cwd, side, 1)
            result.attempts.append(attempt)
            if side == "current":
                for number in range(2, check.retries + 2):
                    if not _needs_retry(attempt):
                        break
                    attempt = self._execute(check, config, cwd, side, number)
                    result.attempts.append(attempt)
        current_attempts = [a for a in result.attempts if a.side == "current"]
        base_attempt = next((a for a in result.attempts if a.side == "base"), None)
        current = current_attempts[0]
        base_env = base_attempt.environment if base_attempt else None
        result.comparison_validity = comparison_validity(base_env, current.environment) if current.environment else "UNCONFIRMED"
        result.states = classify(check, base_attempt, current_attempts, result.comparison_validity)
        return result

    def _setup(self, check: Check, config: Config, snapshots: Snapshots,
               side: str, cwd: Path) -> list[Attempt]:
        attempts: list[Attempt] = []
        variables = {"base": str(snapshots.base), "current": str(snapshots.current), "side": side}
        for command in (config.install, config.setup, check.setup):
            if not command:
                continue
            expanded = command
            for key, value in variables.items():
                expanded = expanded.replace("{" + key + "}", value)
            attempt = self._execute_command(expanded, cwd, side, 0,
                                            check.timeout, config, check, parse=False)
            attempts.append(attempt)
            if attempt.error or attempt.exit_code != 0:
                if not attempt.error:
                    attempt.error = f"setup command exited {attempt.exit_code}"
                    attempt.error_kind = "setup_failed"
                break
        return attempts

    def _execute(self, check: Check, config: Config, cwd: Path, side: str, number: int) -> Attempt:
        variables = {"base": str(cwd.parent / "base"), "current": str(cwd.parent / "current"), "side": side}
        command = check.command
        for key, value in variables.items():
            command = command.replace("{" + key + "}", value)
        return self._execute_command(command, cwd, side, number, check.timeout, config, check, parse=True)

    def _execute_command(self, command: str, cwd: Path, side: str, number: int,
                         timeout: int, config: Config, check: Check, parse: bool) -> Attempt:
        started = utc_now()
        import time
        monotonic = time.monotonic()
        exit_code: int | None = None
        signal_number: int | None = None
        timed_out = False
        error = ""
        error_kind = ""
        stdout = stderr = ""
        popen_kwargs: dict[str, object] = {}
        if os.name == "posix":
            popen_kwargs["start_new_session"] = True
        try:
            process = subprocess.Popen(command, shell=True, cwd=cwd, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                env=dict(os.environ), **popen_kwargs)
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                error = f"command timed out after {timeout} seconds"
                error_kind = "timeout"
                if os.name == "posix":
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    process.kill()
                stdout, stderr = process.communicate()
            exit_code = process.returncode
            if exit_code is not None and exit_code < 0:
                signal_number = -exit_code
        except FileNotFoundError as exc:
            error, error_kind = str(exc), "command_not_found"
        except OSError as exc:
            error, error_kind = str(exc), "infrastructure"
        ended = utc_now()
        duration = time.monotonic() - monotonic
        secrets = set(config.env + check.env)
        stdout = _redact(stdout, secrets) if self.redact_logs else stdout
        stderr = _redact(stderr, secrets) if self.redact_logs else stderr
        stem = f"{_safe_name(check.check_id)}-{side}-{number}"
        stdout_path = self.log_dir / f"{stem}.stdout.log"
        stderr_path = self.log_dir / f"{stem}.stderr.log"
        stdout_path.write_text(stdout, encoding="utf-8")
        stderr_path.write_text(stderr, encoding="utf-8")
        environment = fingerprint_environment(side, cwd, config, check)
        report_path = (cwd / check.report) if check.report else None
        parsed = ParseResult()
        report_artifact = ""
        if parse and not timed_out and not error:
            parsed = parse_attempt(check, str(cwd), exit_code, stdout, stderr, report_path)
            error, error_kind = parsed.error, parsed.error_kind
            missing_command = exit_code in {126, 127, 9009} or (
                "is not recognized as an internal or external command" in stderr.lower()
            )
            if missing_command:
                error = f"command is unavailable or not executable (shell exit {exit_code})"
                error_kind = "command_not_found"
                parsed.observations = []
            if report_path and report_path.is_file():
                destination = self.log_dir / f"{stem}-{Path(check.report).name}"
                destination.write_bytes(report_path.read_bytes())
                report_artifact = _relative_artifact(destination, self.artifact_root)
        elif timed_out:
            parsed = ParseResult()
        observations = parsed.observations if parse else []
        if parse and not observations and not error:
            error, error_kind = "adapter produced no observations", "empty_result"
        return Attempt(side, number, command, started, ended, round(duration, 6), exit_code,
            signal_number, timed_out, sha256_text(stdout), sha256_text(stderr),
            _relative_artifact(stdout_path, self.artifact_root), _relative_artifact(stderr_path, self.artifact_root),
            report_artifact, error, error_kind, observations, environment)

    def _dependency_check(self, revisions: Revisions, config: Config) -> CheckResult:
        check = Check("dependencies", "process", "PyPI registry metadata", mode="custom-differential")
        result = CheckResult(check.check_id, check.runner, check.mode, check.command,
                             {"supports_base_run": False, "supports_current_only": True,
                              "supports_fingerprint": True, "supports_numeric_delta": False})
        diff = differ.get_diff(commit=revisions.merge_base, cwd=str(self.repository))
        risks = depcheck.check_dependencies(diff.new_dependencies)
        observations: list[Observation] = []
        for risk in risks:
            if risk.exists is None:
                status, category = ObservationStatus.FAIL.value, "dependency.infrastructure"
            elif risk.risk_level == "safe":
                status, category = ObservationStatus.PASS.value, "dependency.safe"
            else:
                status, category = ObservationStatus.FAIL.value, "dependency." + risk.risk_level
            from .fingerprints import failure_fingerprint
            observations.append(Observation(risk.package, status,
                failure_fingerprint(check.check_id, risk.package, category, risk.reason),
                risk.reason, category, details={"exists": risk.exists, "age_days": risk.age_days,
                "weekly_downloads": risk.weekly_downloads, "similar_packages": risk.similar_packages}))
        now = utc_now()
        result.attempts = [Attempt("current", 1, check.command, now, now, 0, 0, observations=observations)]
        if not risks:
            result.states = [StateRecord(check.check_id, Outcome.NOT_APPLICABLE.value, check.check_id,
                                         reason="no newly added Python dependencies")]
        else:
            for obs in observations:
                state = (Outcome.PASS if obs.status == ObservationStatus.PASS.value
                         else Outcome.INFRA if obs.category == "dependency.infrastructure"
                         else Outcome.NEW if obs.category == "dependency.dangerous" or config.fail_on_suspicious
                         else Outcome.UNKNOWN)
                result.states.append(StateRecord(obs.subject, state.value, check.check_id,
                                                 obs.fingerprint, current_fingerprint=obs.fingerprint,
                                                 message=obs.message, reason=obs.message))
        result.comparison_validity = "NOT_APPLICABLE"
        return result


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value)


def _relative_artifact(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _needs_retry(attempt: Attempt) -> bool:
    return bool(attempt.error_kind in {"timeout", "infrastructure"} or
                any(o.status == ObservationStatus.FAIL.value for o in attempt.observations))


def _latest_observations(attempts: list[Attempt]) -> dict[str, Observation]:
    latest: dict[str, Observation] = {}
    for attempt in attempts:
        for observation in attempt.observations:
            latest[observation.subject] = observation
    return latest


def classify(check: Check, base: Attempt | None, currents: list[Attempt],
             validity: str) -> list[StateRecord]:
    if not currents:
        return [StateRecord(check.check_id, Outcome.UNKNOWN.value, check.check_id, reason="current revision was not run")]
    first = currents[0]
    latest_attempt = currents[-1]
    def meaningful(attempt: Attempt | None) -> list[Observation]:
        if attempt is None:
            return []
        # Process/generic-JSON/SARIF use a check-level PASS to represent a
        # successful run with no individual findings. It is evidence that the
        # check ran, not a subject which can disappear on the other revision.
        return [o for o in attempt.observations if not (
            o.subject == check.check_id and o.status == ObservationStatus.PASS.value
            and not o.category and not o.location
        )]

    base_obs = {o.subject: o for o in meaningful(base)}
    latest = {o.subject: o for o in meaningful(latest_attempt)}
    latest_including_summary = {o.subject: o for o in latest_attempt.observations}
    all_current = {o.subject: o for attempt in currents for o in meaningful(attempt)}
    subjects = sorted(set(base_obs) | set(all_current))
    if not subjects:
        kind = latest_attempt.error_kind
        if not latest_attempt.error and latest_attempt.observations and all(
                o.status == ObservationStatus.PASS.value for o in latest_attempt.observations):
            failed_earlier = any(o.status == ObservationStatus.FAIL.value
                                 for attempt in currents[:-1] for o in attempt.observations)
            state = Outcome.FLAKY if failed_earlier else Outcome.PASS
            reason = ("a preserved earlier attempt failed; a green retry does not erase it"
                      if failed_earlier else "check completed successfully with no individual findings")
        else:
            state = Outcome.INFRA if kind in {"timeout", "infrastructure", "command_not_found", "setup_failed"} else Outcome.UNKNOWN
            reason = latest_attempt.error or "no observations"
        return [StateRecord(check.check_id, state.value, check.check_id,
                            message=latest_attempt.error, reason=reason)]
    records: list[StateRecord] = []
    for subject in subjects:
        current = latest.get(subject) or latest_including_summary.get(subject) or all_current.get(subject)
        old = base_obs.get(subject)
        fingerprint = current.fingerprint if current else old.fingerprint if old else ""
        record = StateRecord(subject, Outcome.UNKNOWN.value, check.check_id, fingerprint,
            old.fingerprint if old else "", current.fingerprint if current else "",
            current.message if current else old.message if old else "")
        earlier = [o for a in currents[:-1] for o in a.observations if o.subject == subject]
        if latest_attempt.error:
            record.state = Outcome.INFRA.value if latest_attempt.error_kind in {"timeout", "infrastructure", "command_not_found"} else Outcome.UNKNOWN.value
            record.reason = latest_attempt.error
        elif current and current.status == ObservationStatus.PASS.value and any(o.status == ObservationStatus.FAIL.value for o in earlier):
            record.state = Outcome.FLAKY.value
            record.reason = "a preserved earlier attempt failed; a green retry does not erase it"
        elif check.mode == "custom-differential":
            record.state = Outcome.PASS.value if current and current.status == ObservationStatus.PASS.value else Outcome.NEW.value
            record.reason = "specialist command reported a differential result"
        elif check.mode == "current-only":
            if current and current.status == ObservationStatus.PASS.value:
                record.state = Outcome.PASS.value
            elif current and current.status == ObservationStatus.SKIP.value:
                record.state = Outcome.SKIPPED.value
            else:
                record.state = Outcome.UNKNOWN.value
            record.reason = "current observation only; no base/current differential proof"
        elif base is None or base.error:
            record.state = Outcome.UNKNOWN.value
            record.reason = (base.error if base else "base revision was unavailable") + "; no new-failure attribution"
        elif current is None:
            record.state = Outcome.RESOLVED.value if old and old.status == ObservationStatus.FAIL.value else Outcome.UNKNOWN.value
            record.reason = "subject was absent from the current result"
        elif current.status == ObservationStatus.SKIP.value:
            record.state = Outcome.SKIPPED.value
            record.reason = "the adapter reported a skipped subject"
        elif current.status == ObservationStatus.PASS.value:
            record.state = Outcome.RESOLVED.value if old and old.status == ObservationStatus.FAIL.value else Outcome.PASS.value
        elif old is None:
            record.state = Outcome.NEW.value
            record.reason = "failure exists at current but not base"
        elif old.status == ObservationStatus.FAIL.value:
            record.state = Outcome.PRE_EXISTING.value if old.fingerprint == current.fingerprint else Outcome.CHANGED.value
            record.reason = "same failure fingerprint at both revisions" if old.fingerprint == current.fingerprint else "failure fingerprint changed between revisions"
        else:
            record.state = Outcome.NEW.value
            record.reason = "base passed and current failed"
        if validity == "UNCONFIRMED" and record.state in {Outcome.NEW.value, Outcome.CHANGED.value, Outcome.PRE_EXISTING.value}:
            record.state = Outcome.UNKNOWN.value
            record.reason = "environments are not comparable; code-level attribution is unconfirmed"
        records.append(record)
    return records


def _exception_matches(rule: ExceptionRule, state: StateRecord, revisions: Revisions) -> bool:
    revisions_to_match = {revisions.head_commit, revisions.tree_digest, "current"}
    if not fnmatch.fnmatch(state.check, rule.check) or not fnmatch.fnmatch(state.fingerprint, rule.fingerprint) or not fnmatch.fnmatch(state.subject, rule.subject):
        return False
    if not any(fnmatch.fnmatch(revision, rule.revision) for revision in revisions_to_match):
        return False
    try:
        expiry = date.fromisoformat(rule.expires)
    except ValueError:
        return False
    return expiry >= datetime.now(timezone.utc).date() and bool(rule.reason and rule.approver)


def evaluate_policy(states: list[StateRecord], config: Config, revisions: Revisions) -> PolicyDecision:
    allowed = set(config.policy.allowed_states)
    exception_states = set(config.policy.exception_states)
    applied: list[dict[str, object]] = []
    reasons: list[str] = []
    highest = 0
    for state in states:
        if state.state in allowed:
            continue
        matched = next((rule for rule in config.policy.exceptions if _exception_matches(rule, state, revisions)), None)
        if matched:
            state.exception = {"approver": matched.approver, "reason": matched.reason, "expires": matched.expires}
            applied.append({"check": state.check, "subject": state.subject, "fingerprint": state.fingerprint,
                            "approver": matched.approver, "expires": matched.expires})
            continue
        reasons.append(f"{state.check}:{state.subject} is {state.state}")
        candidate = 1
        if state.state == Outcome.INFRA.value:
            candidate = 2
        elif state.state in {Outcome.UNKNOWN.value, Outcome.SKIPPED.value, Outcome.FLAKY.value}:
            candidate = 3
        elif state.state in exception_states:
            candidate = 4
        # Infrastructure > unknown > exception required > ordinary policy failure.
        rank = {0: 0, 1: 1, 4: 2, 3: 3, 2: 4}
        if rank[candidate] > rank[highest]:
            highest = candidate
    if highest == 0:
        verdict = Verdict.PASS
    elif highest == 1:
        verdict = Verdict.FAIL
    elif highest == 2:
        verdict = Verdict.ERROR
    elif highest == 3:
        verdict = Verdict.UNKNOWN
    else:
        verdict = Verdict.EXCEPTION_REQUIRED
    return PolicyDecision(verdict.value, highest, sorted(allowed), sorted(exception_states), applied, reasons)


def _remote(repository: Path) -> str:
    from .gitops import git
    proc = git(repository, "config", "--get", "remote.origin.url", check=False)
    return proc.stdout.strip() if proc.returncode == 0 else ""
