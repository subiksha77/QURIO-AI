# QURIO AI

QURIO AI is a student study workspace with a browser-based frontend and a FastAPI backend. It supports accounts, private documents and notes, study tasks, AI-assisted study workflows, server-graded quizzes and games, progress, and account security.

Core features include PDF, DOCX and TXT uploads; document-grounded chat, analysis, notes and quiz generation (with an optional AI provider); persistent tasks and account progress; CSRF-protected sessions and per-user data isolation; and five browser games whose scores and XP are checked by the backend.

## Stack and repository layout

- Frontend: HTML, CSS, vanilla JavaScript
- Backend: Python 3.10+, FastAPI, SQLite
- Password hashing and session tokens: Python standard library
- Document extraction: pypdf for PDF; Python standard library for TXT and DOCX
- AI: configurable OpenAI-compatible chat-completions provider (optional)
- Contract: [API_CONTRACT.md](./API_CONTRACT.md)

```text
backend/
  main.py                 FastAPI application and SQLite schema
  requirements.txt        Runtime and test dependencies
  .env.example            Environment variable template
  tests/test_api.py       API, auth, isolation, upload, quiz and XP tests
frontend/
  *.html                  Pages
  js/                     API client and page integrations
```

The database is created at `backend/data/qurio.db` by default. Existing database files are not deleted or reset when the application starts. Uploaded originals and extracted text are stored in SQLite and are user-scoped.

## Local development (Windows PowerShell)

1. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install backend dependencies:

   ```powershell
   python -m pip install -r backend\requirements.txt
   ```

3. Configure the backend:

   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```

   Edit `backend\.env` and set `LLM_API_KEY` to a key from your provider. The backend loads this file at startup; it is ignored by Git. Keep the key out of frontend files and chat messages. Replace `QURIO_SECRET_KEY` with a random value before deployment.

4. Start the API from the repository root:

   ```powershell
   python -m uvicorn backend.main:app --reload
   ```

   The API is at `http://127.0.0.1:8000`; interactive OpenAPI docs are at `http://127.0.0.1:8000/docs`.

5. In another terminal, serve the frontend:

   ```powershell
   python -m http.server 5500 --directory frontend
   ```

   Open `http://127.0.0.1:5500`. The default frontend API origin is `http://127.0.0.1:8000`. Configure exact frontend origins in `CORS_ORIGINS` if the frontend uses a different host or port.

## Environment configuration

| Variable | Required | Purpose |
|---|---:|---|
| `QURIO_ENV` | No | `development` by default; set `production` to require a secret and force Secure cookies |
| `QURIO_SECRET_KEY` | Production | HMAC key for signed CSRF tokens; use a random secret of at least 32 characters |
| `DATABASE_URL` | No | SQLite URL; default is `sqlite:///./data/qurio.db` relative to `backend/` |
| `CORS_ORIGINS` | No | Comma-separated, exact browser origins; defaults to localhost ports 5500 and 5501 |
| `COOKIE_SECURE` | No | Force Secure cookies; production mode always enables this |
| `LLM_API_KEY` | AI features | Provider credential; alternatively `OPENAI_API_KEY` |
| `LLM_MODEL` | AI features | Model identifier available to your provider account; defaults to `gpt-4o-mini` |
| `LLM_BASE_URL` | AI features | OpenAI-compatible API base URL; defaults to `https://api.openai.com/v1` |
| `FRONTEND_BASE_URL` | Password reset email | Origin used to build reset links |
| `SMTP_HOST`, `SMTP_PORT` | Password reset email | SMTP server, default port 587 |
| `SMTP_USER`, `SMTP_PASSWORD` | If SMTP auth is required | SMTP credentials |
| `SMTP_FROM` | Recommended | Sender address |
| `SMTP_SSL` | No | Set `true` for SMTP-over-SSL rather than STARTTLS |

Without AI credentials, chat, AI summaries, generated notes, and AI quiz generation respond with an actionable `503`; no fake AI output is returned. Password reset requests remain generic; an email is sent only when SMTP is configured. Game and quiz XP is calculated and persisted by the backend, not local storage.

### Configure and verify the AI assistant

The backend sends authenticated requests to the OpenAI-compatible **Chat Completions** endpoint at `{LLM_BASE_URL}/chat/completions`, using a bearer API key, the configured model, and a `messages` array. The implementation uses this API format; it does not require a provider-specific Python SDK. For OpenAI, the existing default base URL is `https://api.openai.com/v1`. The template's `gpt-4o-mini` is only a default model identifier; confirm that the model is available to your provider account or replace it with an identifier your provider supplies.

1. Obtain an API key, a model identifier enabled for that key, and the provider's OpenAI-compatible base URL. Do not send the key to the frontend or commit it.
2. From the repository root, copy `backend\.env.example` to `backend\.env` if you have not already, then edit `backend\.env`:

   ```dotenv
   LLM_API_KEY=your-provider-key
   LLM_MODEL=provider-model-id
   LLM_BASE_URL=https://api.openai.com/v1
   ```

   Replace the model and URL with the values for your provider. `LLM_MODEL` and `LLM_BASE_URL` have OpenAI-oriented defaults, but setting them explicitly avoids using a model or endpoint that your account does not support. The backend also accepts `OPENAI_API_KEY` from its process environment as an alternative key name.

3. Stop and restart the backend after changing the file:

   ```powershell
   # From the repository root; stop the old server with Ctrl+C first.
   python -m uvicorn backend.main:app --reload
   ```

4. Open `http://127.0.0.1:5500`, sign in, open **AI Assistant**, and send a simple question. Then select an uploaded document and ask a question grounded in it, or use one of the summary/revision/practice-question suggestions. A successful response should appear in the conversation; the backend also supports document summaries, generated notes, and document-based quizzes.

The assistant route is `POST /api/agent/chat` and requires an authenticated session plus CSRF token. The frontend displays the backend's safe configuration/provider errors and a typing indicator while waiting. The backend times out provider calls after 30 seconds; provider credentials and raw provider error bodies are not returned to the browser. If a key is absent, the API returns `503` with a setup message. Provider/network errors return a sanitized `502`.

## Tests and checks

From the repository root:

```powershell
python -m py_compile backend\main.py
python -m pytest backend\tests -q
```

Run JavaScript syntax checks with Node:

```powershell
Get-ChildItem frontend\js\*.js | ForEach-Object { node --check $_.FullName }
```

The automated API suite covers CSRF, account creation/login/logout, expired and invalid sessions, salted password hashes, duplicate registration, user isolation, persisted settings, task XP idempotency, allowed and invalid uploads, download/deletion ownership, server-side quiz and game grading, password-reset invalidation, missing AI credentials, and security/dashboard access. Run the browser workflow in a modern browser for visual and JavaScript interaction testing.

## Troubleshooting

- **`Cannot connect to the QURIO AI backend`**: confirm FastAPI is listening on `127.0.0.1:8000` and that `frontend/js/config.js` uses the same origin.
- **CSRF validation failures**: load `/api/auth/csrf` or send any registration/login request only after the frontend API client has initialized its CSRF cookie and header. Do not reuse tokens from an older browser session.
- **CORS errors**: add the exact frontend origin, including scheme and port, to `CORS_ORIGINS` and restart the backend.
- **AI features return `503`**: confirm `backend\.env` exists, contains a non-empty `LLM_API_KEY`, and has a provider-supported `LLM_MODEL` and OpenAI-compatible `LLM_BASE_URL`; restart Uvicorn after edits. Never paste the key into frontend code or logs.
- **AI features return `502`**: verify the provider is reachable, that the URL is the base URL (not the full `/chat/completions` path), and that the model is enabled for the key. The backend intentionally hides raw provider errors and credentials.
- **Password-reset email is not delivered**: verify SMTP host, port, sender, credentials, TLS mode, and `FRONTEND_BASE_URL`. Reset delivery is intentionally indistinguishable to anonymous users.
- **Database state**: persistent SQLite is at `backend/data/qurio.db` by default. Back up the database before upgrading or moving environments; do not commit it.

## Production preparation

1. Set `QURIO_ENV=production`, a strong `QURIO_SECRET_KEY`, `COOKIE_SECURE=true`, and exact `CORS_ORIGINS`. Never use the development secret or commit `.env`.
2. Configure provider and SMTP credentials through the deployment platform's secret manager.
3. Terminate HTTPS at a trusted reverse proxy and serve the frontend over HTTPS. Restrict proxy access to the API process.
4. Use persistent storage for `DATABASE_URL`'s SQLite file and back it up. SQLite is intended for a single-node deployment; use a managed database and a migration plan before scaling across multiple workers/instances.
5. Run without autoreload, for example `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1`. Monitor logs and database backups; do not expose secrets or uploaded content in logs.
6. Host `frontend/` as static files and set `window.QURIO_API_BASE_URL` before loading `js/config.js` when the API is not at the default URL.

## Team

| Member | Responsibility |
|---|---|
| Member 1 | Frontend development and UI/UX |
| Member 2 | Backend, integration, database, security, testing, and deployment preparation |
