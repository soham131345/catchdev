"""Provider-neutral advisory AI contracts. The deterministic core never imports this package."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Protocol

@dataclass(frozen=True)
class AIRequest:
    task: str
    system_prompt: str
    user_prompt: str
    response_schema: dict[str, Any]
    model: str | None
    max_output_tokens: int = 4096
    timeout_seconds: int = 60
    temperature: float = 0.0

@dataclass(frozen=True)
class AIResponse:
    provider: str
    model: str
    request_id: str | None
    parsed_json: dict[str, Any]
    input_tokens: int | None = None
    output_tokens: int | None = None
    provenance: dict[str, Any] = field(default_factory=dict)

class AIProvider(Protocol):
    name: str
    def generate_json(self, request: AIRequest) -> AIResponse: ...

class AIError(RuntimeError):
    def __init__(self, kind: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.kind, self.retryable = kind, retryable

AUTH_FAILED="AUTH_FAILED"; QUOTA_EXHAUSTED="QUOTA_EXHAUSTED"; RATE_LIMITED="RATE_LIMITED"
TIMEOUT="TIMEOUT"; MODEL_UNAVAILABLE="MODEL_UNAVAILABLE"; INVALID_RESPONSE="INVALID_RESPONSE"
CONTEXT_TOO_LARGE="CONTEXT_TOO_LARGE"; NETWORK_ERROR="NETWORK_ERROR"; PROVIDER_ERROR="PROVIDER_ERROR"
