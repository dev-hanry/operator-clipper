# Connect the AI

The clipper sends candidate moments to the AI service selected in Settings > AI. The service decides whether a moment is worth posting, selects the clip boundaries, and writes the title, description and on-screen text.

## Supported AI services

Choose the provider in Settings > AI (shown as Settings > Active AI in some parts of the interface):

- **Claude Code** — uses your own Claude Code login. Usage counts against the limits of your Claude plan.
- **Anthropic API** — uses your own key from https://console.anthropic.com/. Usage is billed per use by Anthropic.
- **Groq** — uses the Groq OpenAI-compatible API and your Groq API key.
- **Gemini AI Studio** — uses the OpenAI-compatible endpoint from Google AI Studio and your Gemini API key.
- **Ollama** — connects to a local OpenAI-compatible server. A key is not required by default. Set the server URL in Settings > Active AI.
- **OpenCode Go** — uses the OpenCode Go OpenAI-compatible endpoint. The model list is limited to models reported as free.
- **Custom OpenAI-Compatible** — connects to another service that implements the OpenAI-compatible chat completions and models endpoints. Enter its Base URL and add a key if that service requires one.

The available models and vision support depend on the provider. Use the model controls in Settings > Active AI and press **Test AI** to check the active service.

## Manage API keys

Open **Settings > API Keys** to manage keys separately from the active provider settings.

- Add more than one key to a provider.
- Test a key before relying on it.
- Switch to a key or provider from the key-management interface.
- Reorder or remove saved keys.
- The interface masks key values. It does not show the full saved key again.

Keys are stored through the app's secret-storage backend. On macOS this uses Keychain; on Windows it uses Credential Manager. If the operating-system keychain is unavailable, the app can use its restricted local-file fallback under `data/secrets`. Do not share that folder or your API keys.

Existing single-key settings and environment variables remain supported. Multi-key environment variables use the provider name followed by `_API_KEYS` (for example, `GROQ_API_KEYS` or `GEMINI_API_KEYS`). Separate keys with commas or new lines. Environment-provided keys are read by the app; they are not added to the editable list in Settings > API Keys.

## Key rotation and provider failover

**Same-provider key rotation** is automatic. When a request fails with a retryable authentication, quota, rate-limit or temporary server error, the clipper tries another key in that provider's pool. Each available key is tried at most once for that request. Errors that are not considered retryable are returned without cycling through every key.

**Cross-provider failover** is separate and is disabled by default. To enable it, open Settings > AI and turn on the provider-fallback option. When enabled, the clipper can try other configured providers after a retryable failure. A fallback provider uses its own default model rather than sending the primary provider's model ID to a different service.

When cross-provider failover is enabled, the candidate prompt, transcript and (when frames are enabled) frame images can be sent to another provider. That provider may be operated by a different company and may apply separate charges, retention rules and terms. Enable this only if you accept that data sharing and cost behaviour.

## What gets sent

For each candidate moment the clipper sends text such as the stream title, category, a chat summary, a transcript with timestamps and a sensor timeline, plus a contact sheet of frames when frames are enabled. It does not include your API keys or account tokens in the prompt.

## If the AI is unavailable

If the AI is off, fails or times out, the clipper falls back to a heuristic range and templated text instead of losing the moment. You can review and edit those clips as usual.

## Keeping usage under control

- Watch fewer streams at a time, and use the niche pack that fits each stream.
- Raise the minimum number of chat messages for a spike on very large chats.
- Turn frames off if you want smaller requests.
- For past streams, use `--max-clips` and a time range.
- Set provider spending limits where the provider offers them. Key rotation does not increase a provider's quota or remove its billing rules.

## Playbook

The playbook is a plain text file inserted into the AI prompt as "what is working now". The daily trend research rewrites it, and you can edit it by hand in Settings > AI. Older versions are backed up first. See [NICHES.md](NICHES.md).
