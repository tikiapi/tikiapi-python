# Changelog

All notable changes to this project are written down here. The project follows [Semantic Versioning](https://semver.org/).

## 0.1.0 (unreleased)

First release.

- `TikiAPI` and `AsyncTikiAPI` clients; the key falls back to `TIKIAPI_API_KEY`.
- Resources: `models`, `generations` (create, estimate, batch, get, list, cancel, wait, create_and_wait),
  `uploads`, `chat.completions` (with streaming), `audio.speech`, `audio.transcriptions`, `characters`,
  `edits` (create, get, list, cancel, wait, create_and_wait), `account`, `usage`, `status`.
- `TikiAPIError` with the API's error fields; `JobFailedError` and `WaitTimeoutError` for `create_and_wait`.
- Retries with backoff on 429, 5xx and dropped connections for reads, and for orders and edits under an
  idempotency key.
- Typed results (`tikiapi.types`), `py.typed`.
