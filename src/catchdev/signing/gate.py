"""Offline external gate. No evidence command is ever executed."""
from __future__ import annotations
from pathlib import Path
from ..evidence import read_evidence
from ..ai.artifacts import digest
from .ed25519 import verify

def check_gate(evidence: str|Path,*,signature: str|Path|None=None,public_key: str|Path|None=None,trusted_keys: list[str]|None=None,subject_revision: str|None=None,required_checks: list[str]|None=None,policy_digest: str|None=None) -> dict:
    data=read_evidence(evidence)
    checks={c["check_id"] for c in data.get("checks",[])}
    missing=set(required_checks or [])-checks
    if missing: raise ValueError("Missing required checks: "+", ".join(sorted(missing)))
    if policy_digest:
        actual=digest(data.get("policy",{}))
        if actual!=policy_digest: raise ValueError(f"Policy digest mismatch: {actual}")
    if signature:
        if not public_key: raise ValueError("Signature verification requires a public key")
        verify(evidence,signature,public_key,trusted_keys,subject_revision)
    elif trusted_keys or subject_revision: raise ValueError("Revision and trusted-key authentication require a signature")
    return {"valid":True,"run_id":data["run_id"],"exit_code":data["exit_code"],"verdict":data["verdict"]}
