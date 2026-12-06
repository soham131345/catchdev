"""Compatibility-tested generic DSSE and in-toto Statement export, not a vendor gate claim."""
from __future__ import annotations
import base64,json
from pathlib import Path
from .ed25519 import canonical

def intoto_statement(evidence: dict) -> dict:
    return {"_type":"https://in-toto.io/Statement/v1","subject":[{"name":evidence["run_id"],"digest":{"sha256":evidence["evidence_digest"].removeprefix("sha256:")}}],"predicateType":"https://catchdev.dev/predicates/evidence/v0","predicate":{"verdict":evidence["verdict"],"exit_code":evidence["exit_code"],"revisions":evidence["revisions"],"policy":evidence["policy"]}}
def export_dsse(evidence_path: str|Path,output_path: str|Path,signature_path: str|Path|None=None) -> Path:
    evidence=json.loads(Path(evidence_path).read_text()); statement=intoto_statement(evidence)
    envelope={"payloadType":"application/vnd.in-toto+json","payload":base64.b64encode(canonical(statement)).decode(),"signatures":[]}
    if signature_path:
        sig=json.loads(Path(signature_path).read_text()); envelope["signatures"]=[{"keyid":sig["key_id"],"sig":sig["signature"]}]
    out=Path(output_path); out.write_text(json.dumps(envelope,indent=2,sort_keys=True)+"\n"); return out
