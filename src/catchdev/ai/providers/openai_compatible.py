from __future__ import annotations
import os
from ..contracts import *
from .http import request_json,parse_json_text
class OpenAICompatibleProvider:
    name="openai-compatible"
    def __init__(self,base_url: str|None=None,local: bool=False):
        self.base_url=(base_url or os.environ.get("CATCHDEV_AI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.local=local
    def generate_json(self,request):
        key="ollama" if self.local else os.environ.get("OPENAI_API_KEY","")
        if not key: raise AIError(AUTH_FAILED,"OPENAI_API_KEY is not set")
        model=request.model or os.environ.get("CATCHDEV_AI_MODEL") or ("qwen3:8b" if self.local else "gpt-4o-mini")
        payload={"model":model,"temperature":request.temperature,"max_tokens":request.max_output_tokens,"messages":[{"role":"system","content":request.system_prompt},{"role":"user","content":request.user_prompt}],"response_format":{"type":"json_object"}}
        data,response=request_json("POST",self.base_url+"/chat/completions",headers={"Authorization":f"Bearer {key}"},payload=payload,timeout=request.timeout_seconds)
        try: text=data["choices"][0]["message"]["content"]
        except (KeyError,IndexError,TypeError) as exc: raise AIError(INVALID_RESPONSE,"Provider response has no message content") from exc
        usage=data.get("usage",{})
        return AIResponse("ollama" if self.local else self.name,model,data.get("id") or response.headers.get("x-request-id"),parse_json_text(text),usage.get("prompt_tokens"),usage.get("completion_tokens"))
