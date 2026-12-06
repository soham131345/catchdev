"""Two-stage, bounded secret redaction. Reports rules and counts, never secret values."""
from __future__ import annotations
from dataclasses import dataclass
import re
from urllib.parse import urlsplit, urlunsplit

PATTERNS = [
 ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
 ("authorization", re.compile(r"(?i)\b(authorization\s*[:=]\s*(?:bearer|basic)\s+)[^\s,;]+")),
 ("provider_key", re.compile(r"\b(?:AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,})\b")),
 ("assignment", re.compile(r"(?im)\b([A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|COOKIE)[A-Z0-9_]*\s*=\s*)([^\s\n]+)")),
 ("connection", re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s'\"]+", re.I)),
 ("cookie", re.compile(r"(?i)\b(cookie\s*[:=]\s*)[^\n]+")),
]
@dataclass(frozen=True)
class RedactionResult:
    text: str
    counts: dict[str,int]

def redact(text: str, extra_values: list[str] | None = None) -> RedactionResult:
    counts: dict[str,int] = {}
    result = text
    for value in extra_values or []:
        if len(value) >= 4:
            n=result.count(value); result=result.replace(value,"[REDACTED]")
            if n: counts["declared_value"]=counts.get("declared_value",0)+n
    for rule, pattern in PATTERNS:
        def replace(match: re.Match[str]) -> str:
            counts[rule]=counts.get(rule,0)+1
            if rule == "connection":
                try:
                    p=urlsplit(match.group(0)); host=p.hostname or ""; port=f":{p.port}" if p.port else ""
                    return urlunsplit((p.scheme,f"[REDACTED]@{host}{port}",p.path,p.query,""))
                except ValueError: return "[REDACTED_CONNECTION]"
            return (match.group(1)+"[REDACTED]") if match.lastindex else "[REDACTED]"
        result=pattern.sub(replace,result)
    return RedactionResult(result,counts)
