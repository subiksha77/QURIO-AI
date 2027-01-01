# QURIO AI

QURIO AI is a student study workspace with a browser-based frontend and a FastAPI backend. It supports accounts, private documents and notes, study tasks, AI-assisted study workflows, server-graded quizzes and games, progress, and account security.

Core features include PDF, DOCX and TXT uploads; document-grounded chat, analysis, notes and quiz generation (with an optional AI provider); persistent tasks and account progress; CSRF-protected sessions and per-user data isolation; and eight server-verified browser games.

## Features and how they work

| Feature | How to use it and what it does |
|---|---|
| Document-grounded AI tutor | Upload a PDF, DOCX, or TXT file, then open **AI Assistant**, optionally select the document, choose a tutor mode and response language, and ask a question. You can also use explain-back to receive a score and record learning mistakes. AI responses require a configured provider; see [AI setup](#configure-and-verify-the-ai-assistant). |
| Learning paths | In **Learning Paths**, enter a title, subject, goal, and optionally select one of your documents. QURIO creates five ordered milestones, using terms from the document when available. Completing milestones updates saved progress; finishing the path awards XP. |
| Flashcards | In **Flashcards**, create a deck and optionally base it on an uploaded document. Document text is turned into question-and-answer cards; without a document, the deck starts with a goal card. Reveal each answer and rate it **Again**, **Hard**, **Good**, or **Easy**. Reviews update the card's next due date using spaced-repetition intervals. |
| Mind maps | In **Mind Maps**, give the map a title and optionally choose a document. QURIO extracts key terms and lays them out as a root, concept branches, and understand/practice leaves. Maps are saved to your account. |
| Exam preparation | In **Exam Center**, create a plan with a subject, optional date, and optional source document. The plan contains five preparation chapters. Mark chapters complete and enter practice scores to update the readiness indicator; this is a planner, not an automatically generated exam simulator. |
| Brain games | **Brain Games** offers Quick Quiz, Word Scramble, Number Challenge, Memory Match, Focus Sprint, Sequence, Category, and Sorting. The server issues challenges, checks submitted answers or game state, records results, and awards eligible XP. Focus-session time is measured by the server. |
| Coding Lab | Choose a sample Python or JavaScript challenge, write a solution, and submit an attempt. QURIO saves a structural score and feedback. For safety, submitted code is **not executed**, so the score does not verify that a solution produces correct outputs. |
| Career guidance | Enter a target role, interests, and skills on **Career Guidance**. Your profile and a four-step roadmap—fundamentals, portfolio, interviews, and applications—are saved to your account. This is a planning template, not a live job search or labor-market feed. |
| Study rooms | Create a room with a topic, goal, and target duration, then share its invite code. Members can join and exchange saved messages; the owner can end the room. |
| Community questions | Post a subject-tagged question and browse open questions on **Community**. Users can report a post; three reports send it for review. The current page supports questions and reporting, not threaded answers or voting. |
| Learning Twin | **AI Learning Twin** summarizes saved learning settings, activity, streaks, quiz-topic performance, and explain-back mistakes into strengths, growth areas, revision risks, and recommendations. Use **Correct this** and the feedback form to save corrections. Recommendations are evidence-based rules, not external-LLM output, and become more useful as activity is recorded. |
| Classrooms and administration | Teacher or admin accounts can create classrooms, enroll existing student accounts by email, and add assignments. Admins can view platform totals and update other users' roles. These permissions are enforced by the API; student accounts receive a permission error for teacher/admin operations. |
| Offline lessons | From **AI Assistant**, save a generated response as an offline lesson. The app shell is cached by the service worker and lesson text is stored in this browser's IndexedDB; saved lessons can be synced to your account. Private documents, API data, and chat history are not cached, and AI generation still requires a network connection. |

Personal study records—learning paths, flashcard decks, mind maps, exam plans, career profiles, and coding attempts—are persisted in the backend and scoped to the signed-in user. Study rooms are shared with their members, while community questions are visible to signed-in learners. Document-derived paths, cards, and maps use extracted text and do not require an LLM provider.

## Screenshots

See the [complete screenshot gallery](./frontend/screenshots/README.md) for all 30 frontend pages.

On the assistant page, learners can explicitly save generated responses for offline reading. The service worker caches only the static application shell; saved lesson text is stored in browser IndexedDB and can be synchronized to the signed-in account. Local lesson content is unencrypted and should only be saved on a device the learner controls. Private documents, API data, and chat history are not cached for offline use.

## Ownership and demo modes

QURIO AI is a single-developer project maintained in one repository and one coordinated codebase. The same application supports GHCI 27 and AWS Winter League presentations; select a mode under **Settings → Appearance and demo → Presentation mode**. The selected label is saved in this browser and appears on the application pages. The standard mode hides the demo badge.

The presentation mode is presentation metadata only. Selecting **AWS Winter League Demo** does not connect AWS services or change the backend provider. Optional Amazon Bedrock and S3 adapters are available, but require AWS credentials and configured resources and have not been verified against a live account. Cognito, DynamoDB persistence, Lambda/API Gateway, CloudFront hosting, and CloudWatch monitoring are not integrated.

Development is kept in small phases: (1) stabilize the existing application and its API contract, (2) implement and test the required learning features, (3) introduce cloud integrations behind configuration while preserving local development, and (4) validate both demo paths end to end. Finish and verify one phase before moving to the next.

## Stack and repository layout

- Frontend: HTML, CSS, vanilla JavaScript
- Backend: Python 3.10+, FastAPI, SQLAlchemy, SQLite
- Password hashing and sessions: Argon2 hashes and database-backed opaque sessions
- Document extraction: PyMuPDF for PDF, python-docx for DOCX, and UTF-8 for TXT; scanned PDFs use optional local Tesseract OCR
- AI: configurable OpenAI-compatible provider or Amazon Bedrock Converse API (optional)
- Contract: [API_CONTRACT.md](./API_CONTRACT.md)

```text
backend/
  app/main.py             Canonical FastAPI application and router registration
  app/routes/             Authentication, learning, games and account APIs
  main.py                 Compatibility launcher alias (re-exports the canonical app)
  requirements.txt        Runtime and test dependencies
  .env.example            Environment variable template
  tests/test_api.py       API, auth, isolation, upload, quiz and XP tests
frontend/
  *.html                  Pages
  js/                     API client and page integrations
```

The canonical database defaults to `qurio.db` in the repository root (or the configured `DATABASE_URL`). Existing database files are not deleted or reset when the application starts. Uploaded originals are stored under `backend/uploads`; extracted text and chunks are user-scoped in SQLite. `backend.main:app`, if used by an older launch command, only re-exports the canonical application from `backend.app.main`; it does not define a second backend.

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

   Edit `backend\.env` and set `LLM_API_KEY` to a key from your provider. The backend loads this file at startup; it is ignored by Git. Keep the key out of frontend files and chat messages. Replace `SECRET_KEY` with a random value before deployment.

4. Start the API from the repository root:

   ```powershell
   python -m uvicorn backend.app.main:app --reload
   ```

   The API is at `http://localhost:8000`; interactive OpenAPI docs are at `http://localhost:8000/docs`.

5. In another terminal, serve the frontend:

   ```powershell
   python -m http.server 5500 --directory frontend
   ```

   Open `http://localhost:5500`. The default frontend API origin is `http://localhost:8000`; the backend CORS origin defaults to `http://localhost:5500`. Keep the hostname consistent so session cookies are sent correctly.

## Environment configuration

| Variable | Required | Purpose |
|---|---:|---|
| `APP_ENV` | No | `development` by default; set `production` to require a secret |
| `SECRET_KEY` | Production | Secret for session and CSRF security; use a unique random value |
| `DATABASE_URL` | No | SQLAlchemy database URL; default `sqlite:///./qurio.db` from the repository root |
| `FRONTEND_ORIGIN` | No | Exact browser origin allowed by CORS |
| `SESSION_COOKIE_SECURE` | No | Secure cookie flag; enable for HTTPS deployments |
| `SESSION_IDLE_TIMEOUT_MINUTES` | No | Session idle timeout; defaults to 60 minutes |
| `SESSION_MAX_AGE_HOURS` | No | Maximum session age; defaults to 12 hours |
| `MAX_UPLOAD_SIZE_MB` | No | Upload size limit; defaults to 20 MiB |
| `OCR_LANGUAGES` | No | Tesseract language codes for scanned PDFs; defaults to `eng+tam+hin` |
| `UPLOAD_DIR` | No | Local original-file storage directory |
| `LLM_PROVIDER` | AI features | `openai_compatible`, `openai`, or `bedrock`; leave unset to disable AI |
| `LLM_API_KEY` | AI features | Provider credential; keep it in the ignored backend `.env` file |
| `LLM_MODEL` | AI features | Model identifier available to your provider account; defaults to `gpt-4o-mini` |
| `LLM_BASE_URL` | AI features | OpenAI-compatible API base URL; defaults to `https://api.openai.com/v1` |
| `AWS_REGION` | AWS features | Region used by the Bedrock and S3 adapters |
| `DOCUMENT_STORAGE_BACKEND` | No | `local` by default; `s3` selects S3 document storage |
| `S3_BUCKET` | S3 storage | Existing private bucket for user-scoped document objects |
| `EMAIL_PROVIDER` | Password reset email | Set to `sendgrid` to enable SendGrid delivery |
| `EMAIL_API_KEY`, `EMAIL_FROM` | Password reset email | SendGrid credential and sender address |
| `RESET_PASSWORD_URL` | Password reset email | Frontend reset-page URL |

Without AI credentials or AWS Bedrock identity/model access, chat, summaries, notes, and quizzes return an actionable error; no fake AI output is returned. S3 mode requires an existing private bucket and an AWS identity with least-privilege object access to its `users/*` prefixes. Scanned PDFs require Tesseract and the selected language data installed on the API host; if unavailable, upload returns `503` instead of silently accepting an empty extraction. Password reset requests remain generic; an email is sent only when SendGrid is configured. Game and quiz XP is calculated and persisted by the backend, not local storage.

### Configure and verify the AI assistant

The canonical backend sends authenticated requests to the OpenAI-compatible **Chat Completions** endpoint at `{LLM_BASE_URL}/chat/completions`, using a bearer API key, the configured model, and a `messages` array. The implementation uses this API format; it does not require a provider-specific Python SDK. For OpenAI, the existing default base URL is `https://api.openai.com/v1`. The template's `gpt-4o-mini` is only a default model identifier; confirm that the model is available to your provider account or replace it with an identifier your provider supplies.

1. Obtain an API key, a model identifier enabled for that key, and the provider's OpenAI-compatible base URL. Do not send the key to the frontend or commit it.
2. From the repository root, copy `backend\.env.example` to `backend\.env` if you have not already, then edit `backend\.env`:

   ```dotenv
   LLM_API_KEY=your-provider-key
   LLM_MODEL=provider-model-id
   LLM_BASE_URL=https://api.openai.com/v1
   ```

   Replace the model and URL with the values for your provider. `LLM_MODEL` and `LLM_BASE_URL` have OpenAI-oriented defaults, but setting them explicitly avoids using a model or endpoint that your account does not support.    The canonical app reads `LLM_API_KEY` from `backend\.env`; it does not read API keys from frontend code.

3. Stop and restart the backend after changing the file:

   ```powershell
   # From the repository root; stop the old server with Ctrl+C first.
   python -m uvicorn backend.app.main:app --reload
   ```

4. Open `http://localhost:5500`, sign in, open **AI Assistant**, and send a simple question. Then select an uploaded document and ask a question grounded in it, or use one of the summary/revision/practice-question suggestions. A successful response should appear in the conversation; the backend also supports document summaries, generated notes, and document-based quizzes.

The assistant route is `POST /api/agent/chat` and requires an authenticated session plus CSRF token. The frontend displays the backend's safe configuration/provider errors and a typing indicator while waiting. The backend times out provider calls after 45 seconds; provider credentials and raw provider error bodies are not returned to the browser. If a key is absent, the API returns `503` with a setup message. Provider/network errors return a sanitized `502`.

### Optional Amazon Bedrock and S3 adapters

The Bedrock adapter uses the AWS SDK credential provider chain (for example, an AWS profile for local development or an execution role in deployment); it does not use or expose a static AWS key in frontend code. Configure:

```dotenv
LLM_PROVIDER=bedrock
LLM_MODEL=your-enabled-bedrock-model-id
AWS_REGION=ap-south-1
```

For S3 document storage, create a private bucket first and configure `DOCUMENT_STORAGE_BACKEND=s3` and `S3_BUCKET=your-private-bucket`. The adapter stores objects under `users/{user_id}/documents/{document_id}/...`, requests server-side encryption, and checks the owner prefix for reads/deletes. Grant the application identity only the required bucket object actions and scope them to the application prefix. These adapters have automated mock tests; no live AWS account or deployment was available for end-to-end verification.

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

The automated API suite covers CSRF, account creation/login/logout, expired and invalid sessions, salted password hashes, duplicate registration, user isolation, persisted settings, task XP idempotency, allowed and invalid uploads, download/deletion ownership, server-side quiz and game grading, password-reset invalidation, missing AI credentials, learning paths, flashcard reviews, mind maps, exam readiness, coding submissions, career roadmaps, study rooms, community reports, Learning Twin feedback, and teacher/admin permissions. Run the browser workflow in a modern browser for visual and JavaScript interaction testing.

## Deployment and maintenance additions

- **Docker Compose** starts the FastAPI service and an Nginx-served frontend. Copy `backend\.env.example` to `backend\.env` before starting; Docker named volumes persist the database and uploaded files.

  ```powershell
  Copy-Item backend\.env.example backend\.env
  docker compose up --build
  ```

- **SQLite backup helper** copies the configured database file to a timestamped backup. Defaults are `qurio.db` and `backups`; override either path with command-line arguments:

  ```powershell
  python scripts\backup_sqlite.py qurio.db backups
  ```

- **GitHub Actions CI** runs on pushes and pull requests. It installs backend dependencies, compiles the Python package, runs the API tests, and checks frontend JavaScript syntax.

## Troubleshooting

- **`Cannot connect to the QURIO AI backend`**: confirm FastAPI is listening on `localhost:8000` and that `frontend/js/config.js` uses the same origin.
- **CSRF validation failures**: load `/api/auth/csrf` or send any registration/login request only after the frontend API client has initialized its CSRF cookie and header. Do not reuse tokens from an older browser session.
- **CORS errors**: set `FRONTEND_ORIGIN` to the exact frontend origin, including scheme and port, then restart the backend.
- **AI features return `503`**: confirm `backend\.env` exists, contains a non-empty `LLM_API_KEY`, and has a provider-supported `LLM_MODEL` and OpenAI-compatible `LLM_BASE_URL`; restart Uvicorn after edits. Never paste the key into frontend code or logs.
- **AI features return `502`**: verify the provider is reachable, that the URL is the base URL (not the full `/chat/completions` path), and that the model is enabled for the key. The backend intentionally hides raw provider errors and credentials.
- **Password-reset email is not delivered**: verify `EMAIL_PROVIDER`, SendGrid key/sender, and `RESET_PASSWORD_URL`. Reset delivery is intentionally indistinguishable to anonymous users.
- **Database state**: persistent SQLite is at `qurio.db` in the repository root by default. Back up the database before upgrading or moving environments; do not commit it.

## Production preparation

1. Set `APP_ENV=production`, a strong `SECRET_KEY`, `SESSION_COOKIE_SECURE=true`, and exact `FRONTEND_ORIGIN`. Never use the development secret or commit `.env`.
2. Configure provider and SendGrid credentials through the deployment platform's secret manager.
3. Terminate HTTPS at a trusted reverse proxy and serve the frontend over HTTPS. Restrict proxy access to the API process.
4. Use persistent storage for `DATABASE_URL`'s SQLite file and back it up. SQLite is intended for a single-node deployment; use a managed database and a migration plan before scaling across multiple workers/instances.
5. Run without autoreload, for example `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 1`. Monitor logs and database backups; do not expose secrets or uploaded content in logs.
6. Host `frontend/` as static files and set `window.QURIO_API_BASE_URL` before loading `js/config.js` when the API is not at the default URL.

## Solo developer workflow (Windows and VS Code)

Open the one repository in VS Code with `code .`, then use the integrated PowerShell terminal. Start the API with `python -m uvicorn backend.app.main:app --reload` and serve the frontend in a second terminal with `python -m http.server 5500 --directory frontend`. Open `http://localhost:5500`, sign in, and select the presentation under **Settings**. Use `python -m pytest backend\tests -q` and `Get-ChildItem frontend\js\*.js | ForEach-Object { node --check $_.FullName }` before considering a phase verified.
