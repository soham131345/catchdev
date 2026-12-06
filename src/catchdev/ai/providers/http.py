"""Shared bounded HTTP behavior. Redirects are disabled so credentials cannot cross origins."""
from __future__ import annotations
import json
import httpx
from ..contracts import *
def request_json(method: str, url: str, *, headers: dict[str,str], payload: dict, timeout: int) -> tuple[dict,httpx.Response]:
    try:
        response=httpx.request(method,url,headers=headers,json=payload,timeout=timeout,follow_redirects=False)
    except httpx.TimeoutException as exc: raise AIError(TIMEOUT,"AI provider timed out",True) from exc
    except httpx.HTTPError as exc: raise AIError(NETWORK_ERROR,"AI provider network error",True) from exc
    if response.status_code in {301,302,303,307,308}: raise AIError(AUTH_FAILED,"Provider redirect refused; credentials were not forwarded")
    if response.status_code in {401,403}: raise AIError(AUTH_FAILED,"AI authentication failed")
    if response.status_code==429:
        text=response.text.lower(); kind=QUOTA_EXHAUSTED if "quota" in text else RATE_LIMITED
        raise AIError(kind,"AI quota exhausted" if kind==QUOTA_EXHAUSTED else "AI rate limited",kind==RATE_LIMITED)
    if response.status_code==404: raise AIError(MODEL_UNAVAILABLE,"AI model or endpoint unavailable")
    if response.status_code==413: raise AIError(CONTEXT_TOO_LARGE,"AI provider rejected context size")
    if response.status_code>=400:
        try: detail=response.json().get("error",{}).get("message","")
        except ValueError: detail=""
        raise AIError(PROVIDER_ERROR,f"AI provider returned HTTP {response.status_code}: {detail[:1000]}",response.status_code>=500)
    try:
        data=response.json()
        if not isinstance(data,dict): raise ValueError("root is not an object")
        return data,response
    except (ValueError,json.JSONDecodeError) as exc: raise AIError(INVALID_RESPONSE,"Provider returned malformed JSON") from exc
def parse_json_text(text: str) -> dict:
    try:
        value=json.loads(text.strip())
        if not isinstance(value,dict): raise ValueError("response root must be an object")
        return value
    except (json.JSONDecodeError,ValueError) as exc: raise AIError(INVALID_RESPONSE,"Model did not return a JSON object") from exc
