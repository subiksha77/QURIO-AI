# QURIO AI — Personalized Learning Platform

<p align="center"><strong>Learn Smarter. Practice Better. Grow Faster.</strong></p>

QURIO AI is a browser-based study workspace backed by a FastAPI service. Learners can organize study materials, get document-grounded help, practice with quizzes and games, plan study goals, and track progress in one account.

## What you can do

| Area | How it works |
|---|---|
| **Accounts and security** | Register and sign in with Argon2-hashed passwords and database-backed, HTTP-only sessions. CSRF protection, session controls, security events, password reset, account export, and account deletion are available. Reset emails require SendGrid configuration. |
| **AI Study Assistant** | Ask questions in a conversation, optionally select an uploaded document for context, and see source references when available. Choose a tutor mode, response language, and explanation level. Explain-back assessments return a score and record learning mistakes. Browser voice input and speech playback are available where supported. A configured AI provider is required for model-generated answers. |
| **Documents** | Upload PDF, DOCX, and TXT files (20 MiB maximum by default). Text is extracted, split into retrievable chunks, and kept with owner-scoped document records. Scanned PDFs can use optional local Tesseract OCR. Download and delete your own documents; storage can be local or configured for a private S3 bucket. |
| **Notes** | Create, edit, search, export, and delete notes. Generate study notes from documents when an AI provider is configured, and associate notes with source material. |
| **Study Planner** | Create, edit, and delete tasks with descriptions, priorities, and due dates. Mark tasks complete or reopen them; first-time completion can award XP. |
| **Quizzes** | Generate quizzes from uploaded documents, submit answers, and review server-calculated scores and explanations. Correct answers and XP are not trusted from the browser. Topic performance can inform progress and Learning Twin recommendations. |
| **Brain Games** | Play Quick Quiz, Word Scramble, Number Challenge, Memory Match, Focus Sprint, Sequence, Category, and Sorting. The API issues challenges and validates answers or game state; eligible rewards are calculated on the server. Focus time is measured by the server, with rewards gated on a completed focus session. |
| **Dashboard** | See a summary of your current streak, XP, daily goal, challenge, documents, notes, quizzes, pending tasks, and recent activity, with shortcuts to the main study tools. |
| **Progress and motivation** | Review study activity, tasks, quiz/game results, and topic performance. Daily Boost and the dashboard provide a motivational message and challenge; supported completed activities update progress and XP. |
| **Learning paths** | Create a path with a title, subject, goal, and optional source document. QURIO builds five milestones and can use terms from the document. Mark milestones complete to update saved progress; completing a path awards XP. |
| **Flashcards** | Create a deck with an optional document. Source sentences are used to make question-and-answer cards; a deck without a document starts with a goal card. Reveal answers and rate them Again, Hard, Good, or Easy to schedule the next review interval. |
| **Mind maps** | Create a map from a title and optional document. Extracted key terms form a root-and-branch map with understand/practice leaves. Maps are saved to the signed-in account; this term-based generation does not require an LLM. |
| **Exam Center** | Create an exam plan with a subject, optional date, and optional document. Each plan has five preparation chapters. Record chapter completion and practice scores to update the readiness indicator; this is a preparation planner, not an exam simulator. |
| **Coding Lab** | Select a sample Python or JavaScript challenge and submit an attempt for a structural score and feedback. Submitted code is not executed, so the score does not confirm that its output is correct. |
| **Career Guidance** | Save a target role, interests, and skills to receive a four-step planning roadmap covering fundamentals, a portfolio project, interview practice, and applications. It is not a live job board or labor-market feed. |
| **Study Rooms** | Create a room with a topic, goal, and target duration. Members can join with an invite code and exchange saved messages; the owner can end the room. |
| **Community** | Post and browse subject-tagged questions. Signed-in learners can report a question; three reports move it to review. Threaded replies and voting are not included. |
| **Learning Twin** | See a learner profile, activity and streak signals, topic strengths and growth areas, revision risks, and recommendations. It uses saved settings, measured learning activity, quiz-topic performance, and explain-back mistakes; it is rule-based, not external-LLM output. Learners can submit corrections as feedback. |
| **Classrooms and Admin** | Teacher or admin accounts can create classrooms, enroll existing student accounts by email, and add assignments. The Admin page displays platform totals. Role changes are protected by an admin-only API endpoint; the current Admin page does not provide a role-editing form. |
| **Settings and accessibility** | Choose dark or light appearance, language, explanation level, daily study goal, text size, high contrast, low-bandwidth behavior, and notification or sound preferences. Presentation modes under **Settings → Appearance and demo** change the displayed demo label only; they do not enable AWS services. |
| **Offline lessons** | Save an assistant response as an offline lesson in browser IndexedDB. The service worker caches the static app shell, and saved lesson text can be synced to the signed-in account. Private documents, API data, and chat history are not cached. |

Personal study records are scoped to the signed-in user. Study rooms are available to their members, and community questions are shared with signed-in learners. Teacher and admin permissions are enforced by the backend, not just hidden in the interface.

## Screenshots

The [page screenshot gallery](./frontend/screenshots/README.md) contains screenshots for all 30 frontend HTML pages.

## Technology and architecture

- **Frontend:** HTML, CSS, vanilla JavaScript, Fetch API, IndexedDB, and service workers.
- **Backend:** Python, FastAPI, Pydantic, and SQLAlchemy.
- **Database:** SQLite by default; set `DATABASE_URL` to use another supported SQLAlchemy database.
- **Authentication:** Argon2 password hashes, opaque database-backed sessions, HTTP-only cookies, and CSRF protection.
- **Documents:** PyMuPDF for PDFs, python-docx for DOCX, UTF-8 for TXT, and optional Tesseract OCR for scanned pages.
- **AI:** Optional OpenAI-compatible Chat Completions provider or Amazon Bedrock Converse API.
- **Optional integrations:** Private S3 document storage and SendGrid password-reset delivery.

```text
Browser (frontend pages, accessibility, offline lesson storage)
        | authenticated REST requests
        v
FastAPI (auth, documents, learning, games, roles, progress)
        |                     |
        v                     v
SQLAlchemy / database    Optional AI provider
        |
        +-- Local uploads or optional private S3 storage
```

By default, the database is `qurio.db` in the repository root and uploaded originals are stored under `backend/uploads`. The Docker Compose configuration uses named volumes for its database and upload storage. Existing database files are not deleted at startup.

## Repository layout

```text
backend/
  app/main.py              FastAPI app and router registration
  app/models.py            Database models
  app/routes/              Authentication, documents, learning, games, and platform APIs
  app/services.py          Shared document, AI, and progress services
  requirements.txt         Python dependencies
  tests/                   API and adapter tests
frontend/
  *.html                   Application pages
  css/                     Shared and page-specific styles
  js/                      API client and page behavior
  screenshots/             README gallery and page captures
scripts/
  backup_sqlite.py         Timestamped SQLite backup helper
Dockerfile                 API container
docker-compose.yml         API and Nginx frontend services
nginx.conf                 Static hosting and API proxy configuration
API_CONTRACT.md            HTTP API contract
```

## Run locally

### Prerequisites

- Python 3.10 or later.
- Git.
- Node.js if you want to run the JavaScript syntax checks.
- Tesseract with the required language packs only if scanned-PDF OCR is needed.
- An AI provider key only if you want model-generated assistant responses, notes, or quizzes.

### Windows PowerShell

Clone the repository, then create the environment from its root:

```powershell
git clone https://github.com/subiksha77/QURIO-AI.git
Set-Location QURIO-AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` as needed, then start the API:

```powershell
python -m uvicorn backend.app.main:app --reload
```

In a second terminal, from the repository root, serve the frontend:

```powershell
python -m http.server 5500 --directory frontend
```

Open `http://localhost:5500`. The API is at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. Keep the hostname consistent (`localhost` or `127.0.0.1`) so browser cookies and CORS origins match.

### Linux or macOS

Clone the repository, then create the environment from its root:

```bash
git clone https://github.com/subiksha77/QURIO-AI.git
cd QURIO-AI
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

Start the API with `python -m uvicorn backend.app.main:app --reload`, then serve `frontend/` in another terminal with `python -m http.server 5500 --directory frontend`.

## Configuration

`backend/.env.example` lists supported variables. The copied `backend/.env` is ignored by Git; do not commit real credentials.

| Variable | Purpose |
|---|---|
| `APP_ENV` | `development` by default; use `production` for deployment settings. |
| `SECRET_KEY` | Session/CSRF security secret; replace the example value with a unique random value. |
| `DATABASE_URL` | SQLAlchemy URL; defaults to `sqlite:///./qurio.db` when launched from the repository root. |
| `FRONTEND_ORIGIN`, `FRONTEND_ORIGINS` | Allowed frontend origins for CORS. Use the exact scheme, host, and port. |
| `SESSION_IDLE_TIMEOUT_MINUTES`, `SESSION_MAX_AGE_HOURS` | Session idle and maximum-age limits. |
| `SESSION_COOKIE_SECURE` | Set to `true` when serving over HTTPS. |
| `MAX_UPLOAD_SIZE_MB` | Upload limit; defaults to 20 MiB. |
| `OCR_LANGUAGES` | Tesseract language codes; defaults to `eng+tam+hin`. |
| `UPLOAD_DIR` | Local document storage directory. |
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | Optional OpenAI-compatible or Bedrock AI configuration. |
| `AWS_REGION` | Region for optional Bedrock and S3 adapters. |
| `DOCUMENT_STORAGE_BACKEND`, `S3_BUCKET` | Use `s3` and an existing private bucket to enable S3 document storage. |
| `EMAIL_PROVIDER`, `EMAIL_API_KEY`, `EMAIL_FROM` | Optional SendGrid password-reset email configuration. |
| `RESET_PASSWORD_URL` | Frontend URL used in password reset links. |

### Configure the AI assistant

The OpenAI-compatible provider uses `{LLM_BASE_URL}/chat/completions`. For OpenAI, the template URL is `https://api.openai.com/v1`; choose a model enabled for your account.

```dotenv
LLM_PROVIDER=openai_compatible
LLM_API_KEY=your-provider-key
LLM_MODEL=provider-model-id
LLM_BASE_URL=https://api.openai.com/v1
```

Restart Uvicorn after changing the environment. Sign in, open **AI Assistant**, and send a question. To ground an answer in a file, upload the document and select it in the assistant. When provider credentials are absent or a provider fails, the API returns a configuration/provider error rather than fabricated AI output. Keep keys on the backend; never place them in frontend code.

### Optional AWS and email integrations

For Bedrock, set `LLM_PROVIDER=bedrock`, `LLM_MODEL` to an enabled Bedrock model ID, and `AWS_REGION`; the AWS SDK credential chain supplies identity. For S3, set `DOCUMENT_STORAGE_BACKEND=s3` and `S3_BUCKET` to an existing private bucket. The adapter scopes document objects to the user's prefix. For password-reset mail, configure `EMAIL_PROVIDER=sendgrid`, `EMAIL_API_KEY`, and `EMAIL_FROM`.

The AWS adapters have automated mock coverage; live AWS and SendGrid accounts are required to verify those external integrations.

## Docker Compose

The Compose setup runs the FastAPI service and an Nginx-served frontend. `backend/.env` must exist because it is referenced by the Compose file.

```powershell
Copy-Item backend\.env.example backend\.env
docker compose up --build
```

The frontend is served on port 5500 and the API on port 8000. Docker named volumes persist the database and uploaded originals. Replace development secrets and configure HTTPS and secure cookies before production use.

## Tests and checks

From the repository root:

```powershell
python -m pytest backend\tests -q
Get-ChildItem frontend\js\*.js | ForEach-Object { node --check $_.FullName }
node --check frontend\service-worker.js
```

The API tests cover authentication, CSRF, session expiration, account isolation, uploads, AI-provider errors, server-side quiz/game grading, new learning tools, Learning Twin, community/study rooms, and role-protected classroom/admin routes. GitHub Actions runs backend compilation and tests plus frontend JavaScript syntax checks on pushes and pull requests.

## Troubleshooting

- **Cannot connect to the backend:** confirm Uvicorn is listening on port 8000 and `frontend/js/config.js` points to the same API host.
- **CORS or session-cookie errors:** use the same hostname consistently and set `FRONTEND_ORIGIN` (or `FRONTEND_ORIGINS`) to the exact frontend origin, including scheme and port.
- **AI returns `503`:** configure a non-empty `LLM_API_KEY`, a supported provider, model, and base URL, then restart the backend.
- **AI returns `502`:** check provider availability and model access. The API intentionally hides credentials and raw provider error bodies.
- **Reset email is not delivered:** check the SendGrid provider, API key, sender address, and `RESET_PASSWORD_URL`. Email delivery is disabled unless configured.
- **Scanned PDF text is missing:** install Tesseract and the language packs listed in `OCR_LANGUAGES` on the backend host.

## Security, privacy, and implementation boundaries

- Private documents and personal study records are checked against the signed-in owner. Classrooms, rooms, and admin APIs enforce membership or role requirements on the server.
- AI prompts treat user and document text as untrusted input; common instruction-override patterns are flagged. This is a guardrail, not a guarantee that arbitrary documents are safe.
- In the Coding Lab, submissions are structurally checked and saved; arbitrary code is never executed.
- Study-room messages are persisted through REST requests; the app does not provide WebSocket-based live synchronization.
- Community supports posting, listing, and reporting questions, not threaded answers or voting.
- The Admin page displays summary counts. Role changes are exposed through a protected API route, not a role-editing interface in that page.
- Optional Bedrock, S3, and SendGrid integrations require separately configured credentials/resources and have not been verified against live provider accounts.
- Local offline lessons are stored unencrypted in browser IndexedDB. Use a device you control. Private documents, API responses, and chat history are excluded from the service-worker cache.

For production, set `APP_ENV=production`, use a unique `SECRET_KEY`, enable secure cookies over HTTPS, restrict CORS to the real frontend origin, and keep secrets in a deployment secret manager. SQLite is suitable for a single-node setup; plan a database migration before scaling across multiple workers or instances.

## Back up the local database

The helper copies a SQLite database to a timestamped file. Defaults are `qurio.db` and `backups`:

```powershell
python scripts\backup_sqlite.py qurio.db backups
```

Back up before upgrades or moving environments. Do not commit the database, user uploads, or generated backups.

## Contributing and license

Contributions and suggestions are welcome. Test affected behavior and keep API request/response changes consistent with [API_CONTRACT.md](./API_CONTRACT.md). Do not submit credentials, private user data, database files, or uploaded documents.

No `LICENSE` file is currently present. Usage and redistribution rights are therefore not specified by a project license.

---

<p align="center"><strong>QURIO AI</strong><br>Learn Smarter. Practice Better. Grow Faster.</p>
