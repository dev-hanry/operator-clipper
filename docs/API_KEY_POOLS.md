# API key pools and automatic rollover

Operator Clipper supports multiple API keys per provider. It stores keys in the
existing local secret store. The pool manager is available in **Settings > AI >
API key pool**.

## Manage keys in the UI

1. Open **Settings** and select **AI**.
2. Find **API key pool**.
3. Select the provider you want to manage.
4. Paste a key and select **Add key**.
5. The key appears as a masked label. The complete key is never sent back to
   the browser.
6. Use the up and down buttons to change the saved-key order.
7. Use **Remove** to delete one key from the saved pool.

The manager supports Anthropic, Groq, Gemini AI Studio, Ollama, OpenCode Go,
and Custom OpenAI-compatible providers.

Keys saved in the existing single-key fields and keys supplied through
environment variables remain supported. The manager counts these as additional
external keys, but it does not let the UI remove or reorder them. Manage those
keys through their original Settings field or environment configuration.

## Add keys outside the UI

A provider-specific environment variable can contain multiple keys. Separate
keys with commas or new lines. For example:

```powershell
$env:GROQ_API_KEYS = "KEY_ONE,KEY_TWO"
```

Supported multi-key environment variables:

- `ANTHROPIC_API_KEYS`
- `GROQ_API_KEYS`
- `GEMINI_API_KEYS`
- `OLLAMA_API_KEYS`
- `OPENCODE_API_KEYS`
- `CUSTOM_API_KEYS`

The Python API is also available:

```python
from clipper import api_pool

api_pool.add_key("groq", "YOUR_GROQ_KEY")
api_pool.add_key("groq", "YOUR_SECOND_GROQ_KEY")
api_pool.add_key("anthropic", "YOUR_ANTHROPIC_KEY")
```

Supported pool names match the provider IDs:
`anthropic`, `groq`, `gemini`, `ollama`, `opencode`, and `custom`.

## Key rotation

- The pool starts each request from the next position in its round-robin order.
- If a request gets an authentication, permission, rate-limit, quota, timeout,
  conflict, or server error, the next key is tried.
- A key is tried at most once for one request.
- Invalid requests (for example, HTTP 400 model or payload errors) are not
  retried with every key.
- A key that failed before is not permanently disabled. It can be tried again
  on a later request.
- API keys are never included in status responses or masked labels.
- Keys saved in the UI use the configured secret backend (OS credential store
  when available, otherwise the existing protected file store).

## Cross-provider fallback

Cross-provider fallback is **off by default**. Open **Settings > AI** and turn
on **Allow cross-provider failover** to opt in. This is separate from
same-provider key rotation, which remains automatic.

When the selected API provider runs out of usable keys or returns an
authentication, quota/rate-limit, or transient server error, the router can
try another configured API provider only when this setting is enabled.

The model selected in Settings belongs to the primary OpenAI-compatible
provider only. On failover, the router resolves the fallback provider's own
default text and vision models. A custom Groq model is not sent to Gemini, and
a custom Gemini model is not sent to Groq. Providers without a built-in default
model (currently Ollama, OpenCode Go, and Custom) are skipped as automatic
fallback targets. Their model settings are currently shared with the primary
provider, so they do not yet have independent fallback-model configuration.

The router does not retry a bad request (HTTP 400). Provider request formats,
available models, pricing, and quotas remain provider-specific. A fallback
provider may incur separate charges and receives the request content, so only
configure providers you trust and are willing to use as backups.
