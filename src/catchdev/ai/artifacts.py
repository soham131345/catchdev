from __future__ import annotations
import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from typing import Any
from .contracts import AIRequest,AIResponse
from .prompts import PROMPT_VERSION

def digest(value: Any) -> str:
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    return "sha256:"+hashlib.sha256(raw).hexdigest()
def write_artifact(path: str|Path,kind: str,evidence: dict,request: AIRequest,response: AIResponse,redactions: dict,prompt_path: str="") -> Path:
    data={"schema_version":kind,"created_at":datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),"run_id":evidence.get("run_id"),"evidence_digest":evidence.get("evidence_digest"),"provider":response.provider,"requested_model":request.model,"actual_model":response.model,"prompt_template_version":PROMPT_VERSION,"response_schema_version":request.response_schema["properties"]["schema_version"]["const"],"request_id":response.request_id,"input_tokens":response.input_tokens,"output_tokens":response.output_tokens,"redactions":redactions,"prompt_digest":digest(request.user_prompt),"prompt_file":prompt_path,"response":response.parsed_json}
    data["artifact_digest"]=digest(data)
    dest=Path(path); dest.parent.mkdir(parents=True,exist_ok=True); dest.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n",encoding="utf-8"); return dest
