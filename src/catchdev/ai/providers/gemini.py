from __future__ import annotations
import os
from ..contracts import *
from .http import request_json,parse_json_text

_GENERATION_ONLY_CONSTRAINTS={"minLength","maxLength","minItems","maxItems","minimum","maximum","pattern","format","minProperties","maxProperties"}
def serving_schema(value):
    """Remove costly serving bounds while retaining strict local response validation."""
    if isinstance(value,list): return [serving_schema(item) for item in value]
    if isinstance(value,dict): return {key:serving_schema(item) for key,item in value.items() if key not in _GENERATION_ONLY_CONSTRAINTS}
    return value

class GeminiProvider:
    name="gemini"
    def generate_json(self,request):
        key=os.environ.get("GEMINI_API_KEY","")
        if not key: raise AIError(AUTH_FAILED,"GEMINI_API_KEY is not set")
        model=request.model or os.environ.get("CATCHDEV_AI_MODEL") or "gemini-3.6-flash"
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload={"systemInstruction":{"parts":[{"text":request.system_prompt}]},"contents":[{"role":"user","parts":[{"text":request.user_prompt}]}],"generationConfig":{"temperature":request.temperature,"maxOutputTokens":request.max_output_tokens,"responseMimeType":"application/json","responseJsonSchema":serving_schema(request.response_schema)}}
        data,response=request_json("POST",url,headers={"x-goog-api-key":key},payload=payload,timeout=request.timeout_seconds)
        try: text=data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError,IndexError,TypeError) as exc: raise AIError(INVALID_RESPONSE,"Gemini response has no text candidate") from exc
        usage=data.get("usageMetadata",{})
        return AIResponse(self.name,model,response.headers.get("x-request-id"),parse_json_text(text),usage.get("promptTokenCount"),usage.get("candidatesTokenCount"))
