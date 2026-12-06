"""Optional Ed25519 authentication over canonical evidence bytes."""
from __future__ import annotations
import base64,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from typing import Any

def canonical(data: dict[str,Any]) -> bytes:
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
def digest_bytes(data: dict[str,Any]) -> str: return "sha256:"+hashlib.sha256(canonical(data)).hexdigest()
def public_key_id(public_key: Any) -> str:
    from cryptography.hazmat.primitives import serialization
    raw=public_key.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    return "sha256:"+hashlib.sha256(raw).hexdigest()
def generate_key(private_path: str|Path,public_path: str|Path) -> None:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    key=Ed25519PrivateKey.generate()
    Path(private_path).write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    Path(public_path).write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
def sign(evidence_path: str|Path,key_path: str|Path,output_path: str|Path) -> Path:
    from cryptography.hazmat.primitives import serialization
    evidence=json.loads(Path(evidence_path).read_text())
    key=serialization.load_pem_private_key(Path(key_path).read_bytes(),password=None)
    digest=digest_bytes(evidence)
    envelope={"schema_version":"catchdev.evidence-signature.v0","evidence_digest":digest,"algorithm":"ed25519","key_id":public_key_id(key.public_key()),"signed_at":datetime.now(timezone.utc).isoformat().replace("+00:00","Z")}
    # Signature covers canonical evidence exactly. The digest binds the envelope to those bytes.
    envelope["signature"]=base64.b64encode(key.sign(canonical(evidence))).decode()
    out=Path(output_path); out.write_text(json.dumps(envelope,indent=2,sort_keys=True)+"\n"); return out
def verify(evidence_path: str|Path,envelope_path: str|Path,public_path: str|Path,trusted_keys: list[str]|None=None,subject_revision: str|None=None) -> dict:
    from cryptography.hazmat.primitives import serialization
    from cryptography.exceptions import InvalidSignature
    evidence=json.loads(Path(evidence_path).read_text()); envelope=json.loads(Path(envelope_path).read_text())
    if envelope.get("schema_version")!="catchdev.evidence-signature.v0" or envelope.get("algorithm")!="ed25519": raise ValueError("Unsupported signature envelope")
    if envelope.get("evidence_digest")!=digest_bytes(evidence): raise ValueError("Signed evidence digest mismatch")
    public=serialization.load_pem_public_key(Path(public_path).read_bytes())
    if public_key_id(public)!=envelope.get("key_id"): raise ValueError("Public key ID mismatch")
    if trusted_keys is not None and envelope["key_id"] not in trusted_keys: raise ValueError("Signing key is not trusted")
    if subject_revision and evidence.get("revisions",{}).get("head_commit")!=subject_revision: raise ValueError("Subject revision mismatch")
    try: public.verify(base64.b64decode(envelope["signature"],validate=True),canonical(evidence))
    except (InvalidSignature,ValueError) as exc: raise ValueError("Invalid evidence signature") from exc
    return {"valid":True,"key_id":envelope["key_id"],"evidence_digest":envelope["evidence_digest"]}
