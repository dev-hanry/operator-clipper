# API key pools and automatic rollover

Operator Clipper keeps API credentials in its existing secret store. The API
pool adds multiple keys per provider without changing the existing single-key
Settings fields.

## Add multiple keys

Use one of these methods:

1. Set a provider-specific environment variable such as `GROQ_API_KEYS`.
2. Separate keys with commas or new lines.
3. Or add keys through the Python API:

```python
from clipper import api_pool

api_pool.add_key("groq", "YOUR_GROQ_KEY")
api_pool.add_key("groq", "YOUR_SECOND_GROQ_KEY")
api_pool.add_key("anthropic", "YOUR_ANTHROPIC_KEY")
```

Supported pool names match the existing provider IDs:
`anthropic`, `groq`, `gemini`, `ollama`, `opencode`, and `custom`.

Environment variable examples:

- `ANTHROPIC_API_KEYS`
- `GROQ_API_KEYS`
- `GEMINI_API_KEYS`
- `OLLAMA_API_KEYS`
- `OPENCODE_API_KEYS`
- `CUSTOM_API_KEYS`

The existing singular variables (for example `GROQ_API_KEY`) and the
existing Settings key remain supported. Duplicate keys are removed.

## Rollover behaviour

- Requests start at the next key in a provider's round-robin sequence.
- If a request gets an authentication, permission, rate-limit, quota, timeout,
  conflict, or server error, the next key is tried.
- A key is tried at most once for a single request.
- Invalid requests (for example HTTP 400 model or payload errors) are not
  retried with every key.
- API keys are never included in status labels or returned by the label helper.
- Keys added with `api_pool.add_key` use the configured secret backend
  (OS credential store when available, otherwise the existing protected file
  store).

## Cross-provider fallback

When the selected API provider runs out of usable keys or returns an
authentication, quota/rate-limit, or transient server error, the router can
try another configured API provider.

The model selected in Settings belongs to the primary OpenAI-compatible
provider only. On failover, the router resolves the fallback provider's own
default text and vision models. This means a custom Groq model does not get
sent to Gemini, and a custom Gemini model does not get sent to Groq. Providers
without a known default model (currently Ollama, OpenCode Go, and Custom) are
skipped as automatic fallback targets until a model is configured for them.

The router does not retry a bad request (HTTP 400). Provider request formats,
available models, and quotas remain provider-specific.
