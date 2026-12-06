# AI providers Preview

AI is optional. `catch verify`, validation, and replay do not import provider SDKs or require keys. Every response is validated against a bounded schema and saved separately from deterministic evidence.

## Existing agent, zero CatchDev API cost

```bash
catch repair --provider agent --print-request
# Read .catchdev/agent-request/{request.json,prompt.md,schema.json,context.json}
# Produce proposal.json with an existing coding agent.
catch repair --provider agent --accept-proposal proposal.json --approve
```

Approval permits one scoped patch. A fresh verification is always required. The maximum is three attempts. The agent protocol cannot remotely control an IDE.

## Ollama local

Install Ollama separately and explicitly choose a model your hardware can run:

```bash
ollama pull qwen3:8b
ollama serve
catch explain --ai --provider ollama --model qwen3:8b catch-evidence.json
```

The default endpoint is `http://localhost:11434/v1`. CatchDev never downloads models automatically. A missing server or malformed response affects only the advisory operation.

## Gemini eligible free tier

Set `GEMINI_API_KEY` through your secret manager. Select a model actually available to your project:

```bash
catch explain --ai --provider gemini --model YOUR_AVAILABLE_MODEL --allow-external catch-evidence.json
```

Model resolution is CLI, `CATCHDEV_AI_MODEL`, then the documented adapter default. Quota exhaustion stops immediately and never triggers a paid fallback. One correction request is allowed only for malformed structured output.

## Anthropic and OpenAI-compatible

These adapters use the same provider contract and have mocked compatibility tests. Live premium verification is not claimed.

```bash
# Environment: ANTHROPIC_API_KEY
catch explain --ai --provider anthropic --model YOUR_MODEL --allow-external catch-evidence.json

# Environment: OPENAI_API_KEY
catch explain --ai --provider openai-compatible --base-url https://your-endpoint/v1 --model YOUR_MODEL --allow-external catch-evidence.json
```

HTTP redirects are refused so credentials cannot cross origins. CI mocks premium providers. External providers require explicit consent. Local Ollama and agent mode do not use that consent flag.

## Errors

`AUTH_FAILED`, `QUOTA_EXHAUSTED`, `RATE_LIMITED`, `TIMEOUT`, `MODEL_UNAVAILABLE`, `INVALID_RESPONSE`, `CONTEXT_TOO_LARGE`, `NETWORK_ERROR`, and `PROVIDER_ERROR` are advisory errors. They cannot modify an existing verdict.
