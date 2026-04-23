# Test Plan — LLM Data Labeler

Goals
- Validate prompt formatting, JSON extraction, error handling, and client integration behavior without calling the real API during unit tests.

Unit tests (mocked)
- `extract_json`:
  - Valid JSON embedded in text.
  - No JSON → raises `ValueError`.
- `classify_sample`:
  - Valid JSON response → returns parsed result.
  - Invalid JSON → retries then returns `ERROR`.
  - API exception → returns `ERROR` with reason.
- `build_client`:
  - `GROK_API_KEY` present → returns client.
  - `GROK_API_KEY` absent → raises `EnvironmentError`.

Integration (optional)
- Live run against staging key and model to validate end-to-end.

How to run
- `pip install -r requirements.txt`
- `pytest -q`