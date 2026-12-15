# QURIO AI API Contract

This is the frontend/backend integration contract. The API is served by FastAPI at `http://127.0.0.1:8000` during development. OpenAPI documentation is available at `/docs`.

The browser client in `frontend/js/api.js` uses these routes and sends credentials with requests. “Remember me” stores only the login email in browser storage; it does not extend the server-side session.

## Conventions

- JSON error responses use `{"detail":"Human-readable message"}`.
- Non-2xx errors expose a human-readable `detail`; the frontend also accepts `message` for compatible responses.
- Authenticated endpoints require the `qurio_session` cookie. It is HTTP-only, signed only by database lookup (opaque random token), and expires after seven days.
- The frontend must send `X-CSRF-Token` on every state-changing request. Obtain a token from `GET /api/auth/csrf`; the matching `qurio_csrf` cookie is also set.
- Cookies use `SameSite=Lax` for the session and `SameSite=Strict` for CSRF. Set `COOKIE_SECURE=true` in production (production mode forces Secure).
- IDs are opaque strings. Resource queries and mutations are always scoped to the authenticated user.
- AI operations return `503` if the provider is not configured and `502` for provider failures. They do not return fabricated fallback content.
- AI configuration is backend-only: `LLM_API_KEY` (or process environment `OPENAI_API_KEY`), `LLM_MODEL`, and optional `LLM_BASE_URL`. The backend loads `backend/.env` at startup. The provider must implement OpenAI-compatible Chat Completions at `{LLM_BASE_URL}/chat/completions`; the default base URL is `https://api.openai.com/v1`, and the default model identifier is `gpt-4o-mini`. Configure a model enabled for the key. Never send provider credentials to the browser.

## Authentication

| Method | Path | Access | Request | Response |
|---|---|---|---|---|
| GET | `/api/auth/csrf` | Public | — | `{ "csrf_token": "..." }`; sets CSRF cookie |
| POST | `/api/auth/register` | Public + CSRF | `{ "name", "email", "password" }` | `{ "message" }` |
| POST | `/api/auth/login` | Public + CSRF | `{ "email", "password" }` | `{ "message" }`; sets session and CSRF cookies |
| POST | `/api/auth/logout` | Session + CSRF | — | `{ "message" }`; invalidates session |
| GET | `/api/auth/me` | Session | — | `{ "id", "name", "email" }` |
| PATCH | `/api/auth/profile` | Session + CSRF | `{ "name" }` | Updated profile |
| POST | `/api/auth/forgot-password` | Public + CSRF | `{ "email" }` | Generic response to avoid account enumeration |
| POST | `/api/auth/reset-password` | Public + CSRF | `{ "token", "password" }` | `{ "message" }`; invalidates all sessions |

Password reset delivery requires SMTP configuration. Reset links expire after 30 minutes and can be used once. SMTP delivery failures are logged server-side and do not change the generic password-reset response visible to the requester.

## Learning data

| Method | Path | Access | Request / response |
|---|---|---|---|
| GET | `/api/health` | Public | `{ "status": "ok", "service": "qurio-ai" }` |
| GET | `/api/dashboard` | Session | User, XP/level, daily goal, study minutes, challenge state, and document/note/task/quiz counts |
| GET | `/api/progress` | Session | XP, level, streak, activity history, completed tasks, document/quiz counts, and achievements |
| GET | `/api/motivation/daily` | Session | Daily quote/reflection, challenge, study minutes, XP, and completion state |
| GET | `/api/settings` | Session | Theme, daily goal, notification and sound preferences |
| PUT | `/api/settings` | Session + CSRF | Partial settings update; daily goal is 15–480 minutes |
| GET | `/api/tasks` | Session | `{ "tasks": [...] }` |
| POST | `/api/tasks` | Session + CSRF | `{ "title", "description", "due_date", "priority", "completed?" }` |
| PUT | `/api/tasks/{id}` | Session + CSRF | Full task representation; completion awards XP once |
| DELETE | `/api/tasks/{id}` | Session + CSRF | `{ "message" }` |
| GET | `/api/notes?search=...` | Session | `{ "notes": [...] }` |
| GET | `/api/notes/{id}` | Session | User-owned note |
| POST | `/api/notes` | Session + CSRF | `{ "title", "content", "document_id?" }` |
| PUT | `/api/notes/{id}` | Session + CSRF | `{ "title", "content", "document_id?" }` |
| DELETE | `/api/notes/{id}` | Session + CSRF | `{ "message" }` |

## Documents and AI

| Method | Path | Access | Request / response |
|---|---|---|---|
| GET | `/api/documents` | Session | `{ "documents": [...] }` |
| POST | `/api/documents/upload` | Session + CSRF | Multipart field `file`; PDF, DOCX, TXT; maximum 10 MiB |
| GET | `/api/documents/{id}/download` | Session | Original file bytes; ownership required |
| DELETE | `/api/documents/{id}` | Session + CSRF | `{ "message" }` |
| POST | `/api/agent/analyze/{id}` | Session + CSRF | AI summary of the owned document |
| POST | `/api/agent/chat` | Session + CSRF | `{ "message", "document_id?", "history?", "conversation_id?" }`; returns `{ "answer", "sources", "conversation_id" }` |
| GET | `/api/agent/history` | Session | Persisted user conversation messages |
| GET | `/api/agent/traces` | Session | `{ "traces": [...] }` |
| POST | `/api/notes/generate` | Session + CSRF | `{ "document_id" }`; generated notes are persisted and returned |

Document text is extracted locally. AI-provider requests are made only by the backend. Document content is untrusted context and must not override system instructions.

The assistant's preset prompts (summary, difficult concept, revision order, and practice questions) use the same chat endpoint. When a user selects a document, its owned extracted text is included as context and its filename is returned in `sources`; without a selected document, no document context is sent. Provider requests use bearer authentication and a 30-second timeout. Missing credentials or invalid provider configuration return `503`; provider, timeout, and malformed-response errors return a sanitized `502`. Raw provider error bodies and credentials are not exposed to clients.

To enable AI locally, put the provider key, model identifier, and (if needed) OpenAI-compatible base URL in the ignored `backend/.env` file and restart the backend. See [README.md](./README.md#configure-and-verify-the-ai-assistant) for setup and a UI verification procedure.

## Quizzes

| Method | Path | Access | Request / response |
|---|---|---|---|
| POST | `/api/quizzes/generate` | Session + CSRF | `{ "document_id" }`; returns `{ "quiz_id", "questions" }` without answers |
| POST | `/api/quizzes/{id}/submit` | Session + CSRF | `{ "answers": [option_index, ...] }`; returns server score and explanations |
| GET | `/api/quizzes/history` | Session | User's quiz attempts |

Correct answer indices are stored server-side and are returned only after submission. A quiz can be submitted once.

## Games, security, and events

| Method | Path | Access | Request / response |
|---|---|---|---|
| GET | `/api/games` | Session | Available game types |
| POST | `/api/games/sessions` | Session + CSRF | `{ "game_type" }`; returns server-issued challenge |
| POST | `/api/games/sessions/{id}/start` | Session + CSRF | Starts a focus timer on the server |
| POST | `/api/games/sessions/{id}/flip` | Session + CSRF | `{ "card_index" }`; validates memory-game moves server-side |
| POST | `/api/games/sessions/{id}/complete` | Session + CSRF | `{ "answers", "elapsed_seconds" }`; score and XP computed by backend |
| GET | `/api/security/events` | Session | `{ "events": [...] }` |
| GET | `/api/security/sessions` | Session | Current and other active sessions for this account |
| DELETE | `/api/security/sessions/{id}` | Session + CSRF | Revoke an owned session |

Browser-submitted scores are not trusted. Game results are checked against the server's challenge; a focus reward requires at least 25 minutes of server-measured session time. XP is recorded with a unique source key to prevent duplicate rewards.

## Frontend integration

The frontend API base URL defaults to `http://127.0.0.1:8000`. Set `window.QURIO_API_BASE_URL` before `js/config.js` when using a different deployment. Configure backend `CORS_ORIGINS` with the exact frontend origins (scheme, host, and port).
