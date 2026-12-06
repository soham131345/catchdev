# Public benchmark and compatibility status

Run the zero-cost deterministic fixture benchmark:

```bash
python benchmarks/run_benchmark.py
```

`benchmarks/results.json` publishes every denominator, fixture result, runtime, cost, limitation, and unrun case. It is a smoke benchmark, not a claim of general model accuracy.

Full metrics for live evaluations are setup acceptance, invalid-response rate, citation validity, forbidden-proposal rejection, repair success within three attempts, median attempts, regression-test proof rate, redaction false negatives, context and token size, runtime, and deterministic-verdict invariance. Results must be separated by provider, model, and repository.

| Path | Automated status | Live status |
|---|---|---|
| None and deterministic engine | Passing regression suite | No account required |
| Agent package and bounded repair | End-to-end demo passing | Existing agent required |
| Gemini | Mocked protocol and error paths | Not exercised in this environment |
| Ollama | Mocked OpenAI-compatible contract | Server and model unavailable here |
| Anthropic | Mocked compatibility | No paid live call made |
| OpenAI-compatible | Mocked compatibility | No paid live call made |
| SQLite, policy, exceptions, signatures | End-to-end tests passing | Local, zero cost |
| OIDC team API | Signature, claims, and role tests | Self-hosted extension |

Five external developer or team release-candidate trials remain a release acceptance activity, not something code generation can truthfully complete.
