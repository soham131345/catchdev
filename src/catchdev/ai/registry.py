from __future__ import annotations
from .contracts import AIError,PROVIDER_ERROR
from .providers.agent import AgentProvider,NoneProvider
from .providers.gemini import GeminiProvider
from .providers.ollama import OllamaProvider
from .providers.anthropic import AnthropicProvider
from .providers.openai_compatible import OpenAICompatibleProvider
PROVIDERS={"agent":AgentProvider,"none":NoneProvider,"gemini":GeminiProvider,"ollama":OllamaProvider,"anthropic":AnthropicProvider,"openai":OpenAICompatibleProvider,"openai-compatible":OpenAICompatibleProvider}
def create_provider(name: str,base_url: str|None=None):
    if name not in PROVIDERS: raise AIError(PROVIDER_ERROR,f"Unknown AI provider: {name}")
    if name in {"ollama","openai","openai-compatible"}: return PROVIDERS[name](base_url)
    return PROVIDERS[name]()
