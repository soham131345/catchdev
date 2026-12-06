"""Versioned organizational policy bundles with immutable content digests."""
from __future__ import annotations
import json,subprocess
from pathlib import Path
from typing import Any
import hashlib
def digest(value):
    return "sha256:"+hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
REQUIRED={"schema_version","policy_id","required_checks","allowed_outcomes","retry_limits","adapter_constraints","exception_rules","evidence_retention","ai_permissions","external_provider_policy","signature_requirements"}
def validate_policy(data: Any) -> dict:
    if not isinstance(data,dict) or data.get("schema_version")!="catchdev.policy.v0": raise ValueError("Policy must use catchdev.policy.v0")
    missing=REQUIRED-set(data)
    if missing: raise ValueError("Policy fields missing: "+", ".join(sorted(missing)))
    if not isinstance(data["policy_id"],str) or not data["policy_id"]: raise ValueError("policy_id is required")
    for key in ["required_checks","allowed_outcomes"]:
        if not isinstance(data[key],list) or not all(isinstance(x,str) for x in data[key]): raise ValueError(key+" must be a string array")
    if data["ai_permissions"].get("allow_external") and not data["external_provider_policy"].get("allowed_providers"): raise ValueError("External AI requires an allowed provider list")
    return data
def load_policy(path: str|Path) -> dict:
    data=validate_policy(json.loads(Path(path).read_text())); data["policy_digest"]=digest(data); return data
def explain_policy(data: dict) -> dict:
    validate_policy(data)
    return {"policy_id":data["policy_id"],"policy_digest":digest({k:v for k,v in data.items() if k!="policy_digest"}),"required_checks":data["required_checks"],"allowed_outcomes":data["allowed_outcomes"],"external_ai":data["ai_permissions"],"signatures":data["signature_requirements"],"exception_rules":data["exception_rules"],"exit_rule":"ERROR outranks UNKNOWN, then EXCEPTION_REQUIRED, then ordinary policy failure"}
def resolve_protected(path: str,protected_ref: str,repo: str|Path=".") -> dict:
    if not protected_ref or protected_ref.startswith("-") or any(x in protected_ref for x in [".."," ","\x00"]): raise ValueError("A protected policy ref is required in CI")
    result=subprocess.run(["git","show",f"{protected_ref}:{path}"],cwd=repo,text=True,capture_output=True)
    if result.returncode: raise ValueError("Cannot resolve policy from protected ref")
    return validate_policy(json.loads(result.stdout))
