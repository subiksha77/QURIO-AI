# QURIO AI

QURIO AI is a study workspace for uploading learning material, asking document-grounded questions, generating notes and quizzes, managing study tasks, and tracking account progress.

## Features

- PDF, DOCX and TXT uploads with text extraction.
- AI chat, document analysis, notes and quiz generation (requires a configured LLM provider).
- Persistent study tasks, quiz results, progress, XP, settings, motivation check-ins and game sessions.
- Server-side sessions, CSRF protection, per-user data isolation, upload validation and security events.
- Five browser-based mini-games. Their scores are user-reported best-effort, not cheat-proof; XP rewards are calculated and persisted by the backend.

## Requirements

- Python 3.10+
- A modern browser
- Optional: an OpenAI-compatible LLM API for AI features.
- Optional: SendGrid configuration for password-reset email.

## Local setup (Windows PowerShell)

Run commands from the repository root.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Set a strong random `SECRET_KEY` in `backend\.env`. For AI functionality, also set `LLM_PROVIDER=openai_compatible`, `LLM_API_KEY`, and `LLM_MODEL`. For password recovery, configure `EMAIL_PROVIDER=sendgrid`, `EMAIL_API_KEY`, and `EMAIL_FROM`. Without those provider settings, the related endpoints return a clear `503`.

Run the API from the repository root:

```powershell
uvicorn backend.app.main:app --reload --host localhost --port 8000
```

Serve `frontend` on `http://localhost:5500` (for example, with VS Code Live Server configured to use port `5500`). Open `http://localhost:5500`. The frontend API base URL is `http://localhost:8000`; use `localhost` consistently rather than `127.0.0.1`.

The backend loads `backend\.env`. By default, SQLite data is stored in the repository working directory as `qurio.db`, and uploaded files are stored under `backend\uploads`. Both are ignored by Git. Never commit `.env` files or provider credentials.

See [API_CONTRACT.md](API_CONTRACT.md) for the canonical API methods, request/response shapes, cookie/CSRF behavior, and known limitations.

## Tests

Run backend tests from the repository root:

```powershell
python -m pytest backend\tests -q
```

The AI and email flows need valid provider credentials for live provider integration tests. Game score validation is intentionally not described as cheat-proof.
