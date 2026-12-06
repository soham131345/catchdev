"""Versioned, serializable models for differential verification evidence."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

SCHEMA_ID = "https://catchdev.dev/schemas/evidence-v0.json"
SCHEMA_VERSION = "catchdev.evidence.v0"
ADAPTER_API_VERSION = 0


class Outcome(str, Enum):
    PASS = "PASS"
    NEW = "NEW"
    PRE_EXISTING = "PRE_EXISTING"
    CHANGED = "CHANGED"
    RESOLVED = "RESOLVED"
    FLAKY = "FLAKY"
    INFRA = "INFRA"
    SKIPPED = "SKIPPED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"
    EXCEPTION_REQUIRED = "EXCEPTION_REQUIRED"


class ObservationStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"


@dataclass
class Observation:
    subject: str
    status: str
    fingerprint: str
    message: str = ""
    category: str = ""
    location: str = ""
    severity: str = ""
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class EnvironmentFingerprint:
    side: str
    python: str = ""
    platform: str = ""
    tools: dict[str, str] = field(default_factory=dict)
    lockfiles: dict[str, str] = field(default_factory=dict)
    env: dict[str, str] = field(default_factory=dict)
    services: dict[str, str] = field(default_factory=dict)
    dependency_mode: str = "revision-deps"
    digest: str = ""


@dataclass
class Attempt:
    side: str
    number: int
    command: str
    started_at: str
    ended_at: str
    duration_seconds: float
    exit_code: int | None = None
    signal: int | None = None
    timed_out: bool = False
    stdout_sha256: str = ""
    stderr_sha256: str = ""
    stdout_artifact: str = ""
    stderr_artifact: str = ""
    report_artifact: str = ""
    error: str = ""
    error_kind: str = ""
    observations: list[Observation] = field(default_factory=list)
    environment: EnvironmentFingerprint | None = None


@dataclass
class StateRecord:
    subject: str
    state: str
    check: str
    fingerprint: str = ""
    base_fingerprint: str = ""
    current_fingerprint: str = ""
    message: str = ""
    reason: str = ""
    exception: dict[str, Any] | None = None


@dataclass
class CheckResult:
    check_id: str
    runner: str
    mode: str
    command: str
    capabilities: dict[str, bool] = field(default_factory=dict)
    attempts: list[Attempt] = field(default_factory=list)
    states: list[StateRecord] = field(default_factory=list)
    applicability: str = "APPLICABLE"
    comparison_validity: str = "UNCONFIRMED"
    error: str = ""
    setup: dict[str, list[Attempt]] = field(default_factory=lambda: {"base": [], "current": []})


@dataclass
class PolicyDecision:
    verdict: str
    exit_code: int
    allowed_states: list[str]
    exception_states: list[str]
    exceptions_applied: list[dict[str, Any]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


@dataclass
class Evidence:
    schema: str
    schema_version: str
    run_id: str
    created_at: str
    catchdev_version: str
    adapter_api_version: int
    repository: dict[str, Any]
    revisions: dict[str, Any]
    run: dict[str, Any]
    environments: dict[str, EnvironmentFingerprint]
    checks: list[CheckResult]
    policy: PolicyDecision
    verdict: str
    exit_code: int
    evidence_digest: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParseResult:
    observations: list[Observation] = field(default_factory=list)
    error: str = ""
    error_kind: str = ""
    tool_version: str = ""
