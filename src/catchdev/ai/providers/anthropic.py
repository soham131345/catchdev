from __future__ import annotations
import os
from ..contracts import *
from .http import request_json,parse_json_text
class AnthropicProvider:
    name="anthropic"
    def generate_json(self,request):
        key=os.environ.get("ANTHROPIC_API_KEY","")
        if not key: raise AIError(AUTH_FAILED,"ANTHROPIC_API_KEY is not set")
        model=request.model or os.environ.get("CATCHDEV_AI_MODEL") or "claude-sonnet-4-5"
        payload={"model":model,"max_tokens":request.max_output_tokens,"temperature":request.temperature,"system":request.system_prompt,"messages":[{"role":"user","content":request.user_prompt+"\nJSON schema:\n"+__import__('json').dumps(request.response_schema)}]}
        data,response=request_json("POST","https://api.anthropic.com/v1/messages",headers={"x-api-key":key,"anthropic-version":"2023-06-01"},payload=payload,timeout=request.timeout_seconds)
        try: text=next(p["text"] for p in data["content"] if p.get("type")=="text")
        except (KeyError,StopIteration,TypeError) as exc: raise AIError(INVALID_RESPONSE,"Anthropic response has no text") from exc
        usage=data.get("usage",{})
        return AIResponse(self.name,model,data.get("id"),parse_json_text(text),usage.get("input_tokens"),usage.get("output_tokens"))
