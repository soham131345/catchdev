from __future__ import annotations
import json,os
from ..contracts import *
from .http import request_json,parse_json_text

_COSTLY_BOUNDS={"minLength","maxLength","minItems","maxItems","minimum","maximum","pattern","format","minProperties","maxProperties"}
def generation_schema(value):
    """Build a grammar friendly schema; strict local validation still uses the original."""
    if isinstance(value,list): return [generation_schema(item) for item in value]
    if not isinstance(value,dict): return value
    result={key:generation_schema(item) for key,item in value.items() if key not in _COSTLY_BOUNDS and key!="const"}
    if "const" in value:
        constant=value["const"]
        result["enum"]=[constant]
        if "type" not in result:
            result["type"]={str:"string",bool:"boolean",int:"integer",float:"number"}.get(type(constant),"string")
    return result

class OllamaProvider:
    name="ollama"
    def __init__(self,base_url: str|None=None):
        root=(base_url or os.environ.get("CATCHDEV_AI_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.base_url=root[:-3] if root.endswith("/v1") else root
    def generate_json(self,request):
        model=request.model or os.environ.get("CATCHDEV_AI_MODEL") or "qwen3:8b"
        schema=generation_schema(request.response_schema)
        grounded_prompt=request.user_prompt+"\nJSON schema:\n"+json.dumps(request.response_schema,separators=(",",":"))
        payload={
            "model":model,
            "messages":[{"role":"system","content":request.system_prompt},{"role":"user","content":grounded_prompt}],
            "stream":False,
            "think":False,
            "format":schema,
            "options":{"temperature":request.temperature,"num_predict":min(request.max_output_tokens,1024) if request.task=="explain" else request.max_output_tokens},
        }
        data,response=request_json("POST",self.base_url+"/api/chat",headers={},payload=payload,timeout=max(request.timeout_seconds,300))
        try: text=data["message"]["content"]
        except (KeyError,TypeError) as exc: raise AIError(INVALID_RESPONSE,"Ollama response has no message content") from exc
        return AIResponse(self.name,model,data.get("id") or response.headers.get("x-request-id"),parse_json_text(text),data.get("prompt_eval_count"),data.get("eval_count"))
