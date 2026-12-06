"""Evidence persistence, schema validation, integrity checks, and offline replay."""
from __future__ import annotations

import json
from importlib.resources import files
from pathlib import Path
from typing import Any

from .config import Config, ExceptionRule, Policy, load_config
from .engine import evaluate_policy
from .gitops import Revisions
from .fingerprints import digest_json
from .models import Evidence, StateRecord


class EvidenceError(ValueError):
    pass


def write_evidence(evidence: Evidence, path: str | Path) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(evidence.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return destination


def read_evidence(path: str | Path, verify_digest: bool = True) -> dict[str, Any]:
    source = Path(path)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"cannot read evidence: {exc}") from exc
    validate_evidence(data, verify_digest=verify_digest)
    return data


def validate_evidence(data: Any, verify_digest: bool = True) -> None:
    if not isinstance(data, dict):
        raise EvidenceError("evidence root must be an object")
    try:
        import jsonschema
        schema = json.loads(files("catchdev.schemas").joinpath("evidence-v0.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(data)
    except ImportError as exc:
        raise EvidenceError("jsonschema is required to validate evidence") from exc
    except jsonschema.ValidationError as exc:
        location = ".".join(str(part) for part in exc.absolute_path) or "root"
        raise EvidenceError(f"schema validation failed at {location}: {exc.message}") from exc
    if verify_digest and data.get("evidence_digest"):
        supplied = data["evidence_digest"]
        actual = "sha256:" + digest_json({k: v for k, v in data.items() if k != "evidence_digest"})
        if supplied != actual:
            raise EvidenceError(f"evidence digest mismatch: expected {supplied}, calculated {actual}")


def replay_policy(data: dict[str, Any], policy_path: str | Path | None = None, exception_store: str | Path | None = None) -> dict[str, Any]:
    """Re-evaluate observations without executing any repository command."""
    config = Config()
    policy_digest = ""
    if policy_path and str(policy_path).endswith(".json"):
        from .team.policy import load_policy
        bundle = load_policy(policy_path)
        policy_digest = bundle["policy_digest"]
        config.policy = Policy(allowed_states=bundle["allowed_outcomes"])
    elif policy_path:
        config.policy = load_config(policy_path).policy
    else:
        config.policy = Policy(
            allowed_states=data["policy"]["allowed_states"],
            exception_states=data["policy"]["exception_states"],
            exceptions=[ExceptionRule(**item) for item in data["run"].get("policy_exceptions", [])],
        )
    if exception_store:
        from .history.sqlite_store import SQLiteStore
        config.policy.exceptions = [ExceptionRule(check=x["check_id"], fingerprint=x["fingerprint"], subject=x["scope"], reason=x["reason"], approver=x["approver"], expires=x["expires_at"]) for x in SQLiteStore(exception_store).open_exceptions()]
    states = [StateRecord(**{key: value for key, value in item.items() if key in StateRecord.__dataclass_fields__})
              for check in data["checks"] for item in check["states"]]
    revisions_data = data["revisions"]
    revisions = Revisions(
        revisions_data["base_ref"], revisions_data["base_commit"], revisions_data["head_commit"],
        revisions_data["merge_base"], revisions_data["dirty"], revisions_data["changed_files"],
        revisions_data["tree_digest"],
    )
    decision = evaluate_policy(states, config, revisions)
    return {"verdict": decision.verdict, "exit_code": decision.exit_code,
            "reasons": decision.reasons, "exceptions_applied": decision.exceptions_applied,
            "original_verdict": data["verdict"], "original_exit_code": data["exit_code"],
            "evidence_digest": data.get("evidence_digest", ""), "policy_digest": policy_digest}
