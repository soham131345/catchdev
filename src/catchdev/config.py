"""Strict .catchdev.toml loading and validation."""
from __future__ import annotations

import os
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9/3.10
    import tomli as tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import Outcome

DEFAULT_CONFIG = ".catchdev.toml"
VALID_RUNNERS = {"process", "junit", "sarif"}
VALID_MODES = {"differential", "current-only", "custom-differential"}
DEFAULT_ALLOWED = [
    Outcome.PASS.value,
    Outcome.PRE_EXISTING.value,
    Outcome.RESOLVED.value,
    Outcome.NOT_APPLICABLE.value,
]


class ConfigError(ValueError):
    """A configuration is unsafe or invalid."""


@dataclass
class ExceptionRule:
    check: str
    fingerprint: str = "*"
    revision: str = "*"
    subject: str = "*"
    reason: str = ""
    approver: str = ""
    expires: str = ""


@dataclass
class Policy:
    allowed_states: list[str] = field(default_factory=lambda: list(DEFAULT_ALLOWED))
    exception_states: list[str] = field(default_factory=list)
    exceptions: list[ExceptionRule] = field(default_factory=list)


@dataclass
class Check:
    check_id: str
    runner: str
    command: str
    mode: str = "differential"
    report: str = ""
    timeout: int = 600
    retries: int = 0
    setup: str = ""
    needs: list[str] = field(default_factory=list)
    paths: list[str] = field(default_factory=list)
    env: list[str] = field(default_factory=list)
    tool_versions: dict[str, str] = field(default_factory=dict)
    services: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Config:
    version: int = 1
    base: str = "origin/main"
    dependency_mode: str = "revision-deps"
    install: str = ""
    setup: str = ""
    env: list[str] = field(default_factory=list)
    lockfiles: list[str] = field(default_factory=list)
    tool_versions: dict[str, str] = field(default_factory=dict)
    quick: bool = False
    dependency_check: bool = False
    fail_on_suspicious: bool = False
    checks: list[Check] = field(default_factory=list)
    policy: Policy = field(default_factory=Policy)
    source: str = ""
    ai_allow_external: bool = False


def _expect(value: Any, kind: type, label: str) -> Any:
    if not isinstance(value, kind):
        raise ConfigError(f"{label} must be {kind.__name__}")
    return value


def _strings(value: Any, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{label} must be an array of strings")
    return value


def load_config(path: str | os.PathLike[str] = DEFAULT_CONFIG) -> Config:
    source = Path(path)
    if not source.exists():
        if str(path) == DEFAULT_CONFIG:
            return Config(source=str(source))
        raise ConfigError(f"configuration not found: {source}")
    try:
        data = tomllib.loads(source.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeError) as exc:
        raise ConfigError(f"invalid TOML in {source}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("configuration root must be a table")
    version = data.get("version", 1)
    if version != 1:
        raise ConfigError(f"unsupported config version: {version!r}; expected 1")
    run = _expect(data.get("run", {}), dict, "run")
    dependency_mode = run.get("dependencies", run.get("dependency_mode", "revision-deps"))
    if dependency_mode not in {"revision-deps", "same-deps"}:
        raise ConfigError("run.dependencies must be 'revision-deps' or 'same-deps'")
    unknown = run.get("unknown", "fail")
    if unknown != "fail":
        raise ConfigError("run.unknown currently supports only 'fail'; UNKNOWN is never a silent pass")
    checks_data = _expect(data.get("checks", {}), dict, "checks")
    checks: list[Check] = []
    ids: set[str] = set()
    for check_id, raw in checks_data.items():
        _expect(raw, dict, f"checks.{check_id}")
        if not check_id or not check_id.replace("-", "_").replace(".", "_").isalnum():
            raise ConfigError(f"invalid check id: {check_id!r}")
        if check_id in ids:
            raise ConfigError(f"duplicate check: {check_id}")
        ids.add(check_id)
        runner = raw.get("runner", "process")
        if runner not in VALID_RUNNERS:
            raise ConfigError(f"checks.{check_id}.runner must be process, junit, or sarif")
        command = raw.get("command", "")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(f"checks.{check_id}.command is required")
        mode = raw.get("mode", "differential")
        if mode not in VALID_MODES:
            raise ConfigError(f"checks.{check_id}.mode must be one of {sorted(VALID_MODES)}")
        report = raw.get("report", "")
        if runner in {"junit", "sarif"} and (not isinstance(report, str) or not report):
            raise ConfigError(f"checks.{check_id}.report is required for {runner}")
        timeout = raw.get("timeout", 600)
        retries = raw.get("retries", 0)
        if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0:
            raise ConfigError(f"checks.{check_id}.timeout must be a positive integer")
        if not isinstance(retries, int) or isinstance(retries, bool) or not 0 <= retries <= 10:
            raise ConfigError(f"checks.{check_id}.retries must be an integer from 0 to 10")
        known = {"runner", "command", "mode", "report", "timeout", "retries", "setup", "needs", "paths", "env", "tool_versions", "services"}
        checks.append(Check(
            check_id=check_id, runner=runner, command=command, mode=mode,
            report=report, timeout=timeout, retries=retries,
            setup=raw.get("setup", ""), needs=_strings(raw.get("needs"), f"checks.{check_id}.needs"),
            paths=_strings(raw.get("paths"), f"checks.{check_id}.paths"),
            env=_strings(raw.get("env"), f"checks.{check_id}.env"),
            tool_versions=_expect(raw.get("tool_versions", {}), dict, f"checks.{check_id}.tool_versions"),
            services=_expect(raw.get("services", {}), dict, f"checks.{check_id}.services"),
            metadata={k: v for k, v in raw.items() if k not in known},
        ))
    known_ids = {c.check_id for c in checks}
    for check in checks:
        missing = set(check.needs) - known_ids
        if missing:
            raise ConfigError(f"checks.{check.check_id}.needs references unknown checks: {sorted(missing)}")
        if check.check_id in check.needs:
            raise ConfigError(f"checks.{check.check_id} cannot depend on itself")
    policy_data = _expect(data.get("policy", {}), dict, "policy")
    if policy_data.get("bundle"):
        from .team.policy import load_policy
        if os.environ.get("CI"):
            from .team.policy import resolve_protected
            bundle = resolve_protected(str(policy_data["bundle"]), os.environ["CATCHDEV_PROTECTED_POLICY_REF"], source.parent)
        else:
            bundle = load_policy(source.parent / str(policy_data["bundle"]))
        policy_data = {**policy_data, "allow": bundle["allowed_outcomes"]}
        if os.environ.get("CI") and not os.environ.get("CATCHDEV_PROTECTED_POLICY_REF"):
            raise ConfigError("Authoritative CI bundles require CATCHDEV_PROTECTED_POLICY_REF and protected-ref resolution")
    allowed = _strings(policy_data.get("allow"), "policy.allow") or list(DEFAULT_ALLOWED)
    exception_states = _strings(policy_data.get("exception_states"), "policy.exception_states")
    valid_states = {o.value for o in Outcome}
    for state in allowed + exception_states:
        if state not in valid_states:
            raise ConfigError(f"unknown outcome in policy: {state}")
    exceptions: list[ExceptionRule] = []
    for index, raw in enumerate(policy_data.get("exceptions", [])):
        _expect(raw, dict, f"policy.exceptions[{index}]")
        if not raw.get("check") or not raw.get("reason") or not raw.get("approver") or not raw.get("expires"):
            raise ConfigError("every policy exception requires check, reason, approver, and expires")
        exceptions.append(ExceptionRule(**{k: v for k, v in raw.items() if k in ExceptionRule.__dataclass_fields__}))
    return Config(
        version=version, base=run.get("base", "origin/main"), dependency_mode=dependency_mode,
        install=run.get("install", ""), setup=run.get("setup", ""),
        env=_strings(run.get("env"), "run.env"),
        lockfiles=_strings(run.get("lockfiles"), "run.lockfiles"),
        tool_versions=_expect(run.get("tool_versions", {}), dict, "run.tool_versions"),
        quick=bool(run.get("quick", False)), dependency_check=bool(run.get("dependency_check", False)),
        fail_on_suspicious=bool(run.get("fail_on_suspicious", False)), checks=checks,
        policy=Policy(allowed, exception_states, exceptions), source=str(source),
        ai_allow_external=bool(_expect(data.get("ai", {}), dict, "ai").get("allow_external", False)),
    )


def ordered_checks(checks: list[Check]) -> list[Check]:
    """Topologically sort checks; reject dependency cycles before running code."""
    by_id = {c.check_id: c for c in checks}
    temporary: set[str] = set()
    permanent: set[str] = set()
    result: list[Check] = []

    def visit(check: Check) -> None:
        if check.check_id in permanent:
            return
        if check.check_id in temporary:
            raise ConfigError(f"dependency cycle includes {check.check_id}")
        temporary.add(check.check_id)
        for dependency in check.needs:
            visit(by_id[dependency])
        temporary.remove(check.check_id)
        permanent.add(check.check_id)
        result.append(check)

    for item in checks:
        visit(item)
    return result
