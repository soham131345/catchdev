"""Optional self-hosted team API with real OIDC bearer verification and role middleware."""
from __future__ import annotations
import base64,json,time
from pathlib import Path
from wsgiref.simple_server import make_server
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature
from .access import role_allowed
from ..history.sqlite_store import SQLiteStore

def decode_segment(value: str) -> bytes: return base64.urlsafe_b64decode(value+"="*(-len(value)%4))
class OIDCMiddleware:
    def __init__(self,public_key_path: str|Path,issuer: str,audience: str): self.key=serialization.load_pem_public_key(Path(public_key_path).read_bytes()); self.issuer=issuer; self.audience=audience
    def authenticate(self,authorization: str) -> dict:
        if not authorization.startswith("Bearer "): raise PermissionError("OIDC bearer token required")
        token=authorization[7:]; parts=token.split(".")
        if len(parts)!=3: raise PermissionError("Malformed JWT")
        header=json.loads(decode_segment(parts[0])); claims=json.loads(decode_segment(parts[1])); signed=(parts[0]+"."+parts[1]).encode(); signature=decode_segment(parts[2])
        algorithm=header.get("alg")
        try:
            if algorithm=="EdDSA": self.key.verify(signature,signed)
            elif algorithm=="RS256":
                from cryptography.hazmat.primitives.asymmetric import padding
                from cryptography.hazmat.primitives.hashes import SHA256
                self.key.verify(signature,signed,padding.PKCS1v15(),SHA256())
            else: raise PermissionError("Only EdDSA and RS256 OIDC tokens are accepted")
        except InvalidSignature as exc: raise PermissionError("Invalid OIDC signature") from exc
        if claims.get("iss")!=self.issuer or self.audience not in (claims.get("aud") if isinstance(claims.get("aud"),list) else [claims.get("aud")]): raise PermissionError("OIDC issuer or audience mismatch")
        if not isinstance(claims.get("exp"),(int,float)) or claims["exp"]<=time.time(): raise PermissionError("OIDC token expired")
        if not isinstance(claims.get("sub"),str): raise PermissionError("OIDC subject missing")
        return claims
class TeamApplication:
    def __init__(self,store: SQLiteStore,oidc: OIDCMiddleware): self.store=store; self.oidc=oidc
    def __call__(self,environ,start_response):
        try:
            identity=self.oidc.authenticate(environ.get("HTTP_AUTHORIZATION","")); path=environ.get("PATH_INFO","/")
            required="viewer" if environ.get("REQUEST_METHOD")=="GET" else "developer"
            if path.startswith("/policy") or path.startswith("/exceptions"): required="policy_admin"
            if not role_allowed(identity,required): start_response("403 Forbidden",[("Content-Type","application/json")]); return [b'{"error":"insufficient role"}']
            if path=="/health": result={"status":"ok"}
            elif path=="/runs" and environ["REQUEST_METHOD"]=="GET": result=self.store.list_runs()
            elif path.startswith("/runs/") and environ["REQUEST_METHOD"]=="GET": result=self.store.show(path.rsplit("/",1)[-1])
            else: start_response("404 Not Found",[("Content-Type","application/json")]); return [b'{"error":"not found"}']
            raw=json.dumps(result).encode(); start_response("200 OK",[("Content-Type","application/json"),("Content-Length",str(len(raw)))]); return [raw]
        except PermissionError as exc:
            raw=json.dumps({"error":str(exc)}).encode(); start_response("401 Unauthorized",[("Content-Type","application/json")]); return [raw]
        except KeyError:
            start_response("404 Not Found",[("Content-Type","application/json")]); return [b'{"error":"not found"}']
def serve(host: str,port: int,store: SQLiteStore,oidc: OIDCMiddleware): make_server(host,port,TeamApplication(store,oidc)).serve_forever()
