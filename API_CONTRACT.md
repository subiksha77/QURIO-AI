# QURIO AI API Contract

This is the frontend/backend integration contract. Use `localhost` consistently: the API is served by FastAPI at `http://localhost:8000`, and the frontend is served at `http://localhost:5500` during development. OpenAPI documentation is available at `http://localhost:8000/docs`.

The browser client in `frontend/js/api.js` uses these routes and sends credentials with requests. “Remember me” stores only the login email in browser storage; it does not extend the server-side session.

## Conventions

- JSON error responses use `{"detail":"Human-readable message"}`.
- Non-2xx errors expose a human-readable `detail`; the frontend also accepts `message` for compatible responses.
- Authenticated endpoints require the `qurio_session` cookie. It is HTTP-only and opaque; the server stores only its hash. The default idle timeout is 60 minutes and maximum session age is 12 hours.
- The frontend must send `X-CSRF-Token` on every state-changing request. Obtain a token from `GET /api/auth/csrf`; the matching `qurio_csrf` cookie is also set.
- Cookies use `SameSite=Lax` for the session and `SameSite=Strict` for CSRF. Set `SESSION_COOKIE_SECURE=true` for HTTPS deployments.
- IDs are opaque strings. Resource queries and mutations are always scoped to the authenticated user.
- AI operations return `503` if the provider is not configured and `502` for provider failures. They do not return fabricated fallback content.
- AI configuration is backend-only: `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, and optional `LLM_BASE_URL`. The backend loads `backend/.env` at startup. The provider must implement OpenAI-compatible Chat Completions at `{LLM_BASE_URL}/chat/completions`; the default base URL is `https://api.openai.com/v1`, and the default model identifier is `gpt-4o-mini`. Configure a model enabled for the key. Never send provider credentials to the browser.

## Authentication

| Method | Path | Access | Request | Response |
|---|---|---|---|---|
| GET | `/api/auth/csrf` | Public | — | `{ "csrf_token": "..." }`; sets CSRF cookie |
| POST | `/api/auth/register` | Public + CSRF | `{ "name", "email", "password" }` | `{ "message" }` |
| POST | `/api/auth/login` | Public + CSRF | `{ "email", "password" }` | `{ "user": { "id", "name", "email" } }`; sets session and CSRF cookies |
| POST | `/api/auth/logout` | Session + CSRF | — | `{ "message" }`; invalidates session |
| GET | `/api/auth/me` | Session | — | `{ "user": { "id", "name", "email" } }` |
| PATCH | `/api/auth/profile` | Session + CSRF | `{ "name" }` | Updated profile |
| POST | `/api/auth/forgot-password` | Public + CSRF | `{ "email" }` | Generic response to avoid account enumeration |
| POST | `/api/auth/reset-password` | Public + CSRF | `{ "token", "password" }` | `{ "message" }`; invalidates all sessions |

Password reset delivery requires SendGrid configuration. Reset links expire after 30 minutes and can be used once. Delivery failures are logged server-side and do not change the generic password-reset response visible to the requester.

## Learning data

| Method | Path | Access | Request / response |
|---|---|---|---|
| GET | `/api/health` | Public | `{ "status": "ok" }` |
| GET | `/api/dashboard` | Session | `{ "user", "xp", "level", "daily_goal", "studied_today", "challenge_completed", "counts" }`; `counts.quizzes` includes generated and submitted quizzes |
| GET | `/api/progress` | Session | XP, level, streak, activity history, completed tasks, document/quiz counts, and achievements |
| GET | `/api/progress/overview` | Session | XP, level, streak, today's study time, daily target, and resource counts |
| GET | `/api/motivation/daily` | Session | `{ "date", "quote", "explanation", "challenge": { "id", "description", "completed" } }`; challenge completion reflects the XP event awarded by task completion |
| GET | `/api/settings` | Session | Theme, daily goal, notification and sound preferences |
| PUT | `/api/settings` | Session + CSRF | Partial settings update; daily goal is 15–480 minutes |
| GET | `/api/planner/tasks` | Session | `{ "tasks": [...] }` |
| POST | `/api/planner/tasks` | Session + CSRF | `{ "title", "description", "due_date", "priority" }` |
| PUT | `/api/planner/tasks/{id}` | Session + CSRF | Partial task update; first completion awards task XP and daily-challenge XP once |
| DELETE | `/api/planner/tasks/{id}` | Session + CSRF | `{ "message" }` |
| GET | `/api/notes?search=...` | Session | `{ "notes": [...] }` |
| GET | `/api/notes/{id}` | Session | User-owned note |
| POST | `/api/notes` | Session + CSRF | `{ "title", "content", "document_id?" }` |
| PUT | `/api/notes/{id}` | Session + CSRF | `{ "title", "content", "document_id?" }` |
| DELETE | `/api/notes/{id}` | Session + CSRF | `{ "message" }` |
| GET | `/api/offline/lessons` | Session | `{ "lessons": [...] }`; returns up to 100 lessons owned by the account |
| POST | `/api/offline/lessons/sync` | Session + CSRF | `{ "lessons": [{ "client_id", "title", "content", "language" }] }`; upserts up to 25 lessons for the signed-in user |
| DELETE | `/api/offline/lessons/{client_id}` | Session + CSRF | `{ "deleted": true }`; deletes an owned synchronized lesson |

## Documents and AI

| Method | Path | Access | Request / response |
|---|---|---|---|
| GET | `/api/documents` | Session | `{ "documents": [...] }` |
| POST | `/api/documents/upload` | Session + CSRF | Multipart field `file`; PDF, DOCX, TXT; maximum 20 MiB by default; scanned PDF pages require configured Tesseract language data or return `503`; local storage by default or private S3 when configured |
| GET | `/api/documents/{id}/download` | Session | Original file bytes; ownership required; local or configured S3 |
| DELETE | `/api/documents/{id}` | Session + CSRF | `{ "message" }`; removes local file or configured S3 object |
| POST | `/api/agent/analyze/{id}` | Session + CSRF | AI summary of the owned document |
| POST | `/api/agent/chat` | Session + CSRF | `{ "message", "document_id?", "history?", "conversation_id?", "language?": "en"|"ta"|"hi", "learner_level?": "beginner"|"intermediate"|"advanced" }`; returns `{ "answer", "sources", "conversation_id" }` |
| GET | `/api/agent/history` | Session | Persisted user conversation messages |
| GET | `/api/agents/tasks` | Session | `{ "tasks": [...] }`; each task includes the public trace fields |
| POST | `/api/notes/generate` | Session + CSRF | `{ "document_id" }`; generated notes are persisted and returned |

Document text is extracted locally. AI-provider requests are made only by the backend. Document content is untrusted context and must not override system instructions.

The assistant's preset prompts (summary, difficult concept, revision order, and practice questions) use the same chat endpoint. When a user selects a document, its owned extracted text is included as context and its filename is returned in `sources`; without a selected document, no document context is retrieved or sent. Provider requests use bearer authentication and a 45-second timeout. Missing credentials or invalid provider configuration return `503`; provider, timeout, and malformed-response errors return a sanitized `502`. Raw provider error bodies and credentials are not exposed to clients.

To enable AI locally, put the provider key, model identifier, and (if needed) OpenAI-compatible base URL in the ignored `backend/.env` file and restart the backend. Alternatively, set `LLM_PROVIDER=bedrock`, `LLM_MODEL` to an enabled Bedrock model ID, and `AWS_REGION`; boto3 uses the standard AWS credential provider chain. For private document storage, set `DOCUMENT_STORAGE_BACKEND=s3` and `S3_BUCKET`. See [README.md](./README.md#configure-and-verify-the-ai-assistant) for setup. Live AWS credentials and resources are required; mock tests do not establish live integration.

The assistant supports English (`en`), Tamil (`ta`), and Hindi (`hi`) response requests, plus beginner, intermediate, and advanced explanation levels. These preferences are included in the backend system prompt; translation quality depends on the configured model and is not certified. Voice input and speech output use browser Web Speech APIs and are unavailable in browsers that do not implement them. Accessibility choices are browser-local. Low-bandwidth mode disables motion and skips automatic chat-history retrieval.

The assistant can save generated responses as offline lessons in browser IndexedDB, and the service worker caches the static app shell for navigation while offline. API responses, private documents, and authentication data are not cached by the service worker. Saved lesson content is stored unencrypted on the device; use the explicit **Save offline** action only on a device you control. The **Sync** action sends up to 25 saved lessons to the authenticated account, where `client_id` makes repeated syncs idempotent. Lesson records are isolated by user. This does not make the assistant or private documents usable offline.

## Quizzes

| Method | Path | Access | Request / response |
|---|---|---|---|
| POST | `/api/quizzes/generate` | Session + CSRF | `{ "document_id", "question_count?", "difficulty?" }`; returns `{ "quiz_id", "questions" }` with question IDs/options but without answer keys |
| POST | `/api/quizzes/{id}/submit` | Session + CSRF | `{ "answers": [{ "question_id": "...", "selected_index": 0 }] }`; exactly one answer object is required per question; response is `{ "score", "total_questions", "percentage", "awarded_xp", "results" }` |
| GET | `/api/quizzes/history` | Session | User's quiz attempts |
| GET | `/api/quizzes` | Session | `{ "quizzes": [...] }`, including generated and submitted quizzes |

The frontend submits question-ID-based answer objects. `selected_index` may be `null` for an unanswered question from API clients; it is graded incorrect. The page asks learners to answer every question before submission. Correct answer indices and explanations are stored server-side and returned only after submission. A quiz can be submitted once, and the page displays the backend's `awarded_xp` rather than calculating a reward locally.

## Games, security, and events

| Method | Path | Access | Request / response |
|---|---|---|---|
| GET | `/api/games` | Session | Available types: quick, scramble, number, memory, focus, sequence, category, sorting |
| POST | `/api/games/sessions` | Session + CSRF | `{ "game_type" }`; returns server-issued challenge |
| POST | `/api/games/sessions/{id}/start` | Session + CSRF | Starts/resumes a focus timer on the server |
| POST | `/api/games/sessions/{id}/pause` | Session + CSRF | Pauses and records server-measured elapsed focus time |
| POST | `/api/games/sessions/{id}/reset` | Session + CSRF | Resets an unfinished focus timer |
| POST | `/api/games/sessions/{id}/flip` | Session + CSRF | `{ "card_index" }`; validates memory-game moves server-side |
| POST | `/api/games/sessions/{id}/complete` | Session + CSRF | `{ "answers", "elapsed_seconds" }`; score and XP computed by backend |
| GET | `/api/security/events` | Session | `{ "events": [...] }` |
| GET | `/api/security/sessions` | Session | Current and other active sessions for this account |
| DELETE | `/api/security/sessions/{id}` | Session + CSRF | Revoke an owned session |

Browser-submitted scores and elapsed time are not trusted. Game results are checked against the server's challenge; a focus reward requires at least 25 minutes of server-measured active time. The daily task challenge reward is awarded only after a task is completed. XP is recorded with a unique source key to prevent duplicate rewards.

## Frontend integration

The frontend API base URL defaults to `http://localhost:8000`. Set `window.QURIO_API_BASE_URL` before `js/config.js` when using a different deployment. Configure backend `FRONTEND_ORIGIN` with the exact frontend origin (scheme, host, and port); the local default is `http://localhost:5500`. Do not mix `localhost` and `127.0.0.1`, because browser cookies are host-scoped.

GHCI 27 and AWS Winter League presentation selection is browser-local and does not call the API. It changes only the presentation badge; cloud-provider and infrastructure selection are not implemented by this setting.

The following table maps the browser API-client methods to their actual requests. `{id}` values are URL-encoded opaque IDs. GET/DELETE requests have no JSON body; `FormData` uploads use the `file` field.

| Frontend API method | HTTP | Route | Request body | Response |
|---|---|---|---|---|
| `health` | GET | `/api/health` | — | `{ "status" }` |
| `listDocuments` | GET | `/api/documents` | — | `{ "documents": [...] }` |
| `uploadDocument` | POST | `/api/documents/upload` | Multipart `file` | `{ "document": {...} }` |
| `downloadDocument` | GET | `/api/documents/{id}/download` | — | Original file bytes |
| `deleteDocument` | DELETE | `/api/documents/{id}` | — | `{ "message" }` |
| `analyzeDocument` | POST | `/api/agent/analyze/{id}` | `{}` | `{ "document_id", "analysis" }` |
| `chat` | POST | `/api/agent/chat` | `{ "message", "document_id?", "history?", "conversation_id?", "language?", "learner_level?" }` | `{ "answer", "sources", "conversation_id" }` |
| `getChatHistory` | GET | `/api/agent/history` | — | `{ "messages": [...] }` |
| `getTraces` | GET | `/api/agents/tasks` | — | `{ "tasks": [...] }` |
| `listNotes` | GET | `/api/notes?search={query}` | — | `{ "notes": [...] }` |
| `getNote` | GET | `/api/notes/{id}` | — | Note object |
| `createNote` | POST | `/api/notes` | `{ "title", "content", "document_id?" }` | Created note |
| `updateNote` | PUT | `/api/notes/{id}` | Partial note fields | Updated note |
| `deleteNote` | DELETE | `/api/notes/{id}` | — | `{ "message" }` |
| `generateNotes` | POST | `/api/notes/generate` | `{ "document_id" }` | Created note |
| `listTasks` | GET | `/api/planner/tasks` | — | `{ "tasks": [...] }` |
| `createTask` | POST | `/api/planner/tasks` | `{ "title", "description", "due_date", "priority" }` | Created task |
| `updateTask` | PUT | `/api/planner/tasks/{id}` | Partial task fields | Updated task |
| `deleteTask` | DELETE | `/api/planner/tasks/{id}` | — | `{ "message" }` |
| `listQuizzes` | GET | `/api/quizzes` | — | `{ "quizzes": [...] }` |
| `generateQuiz` | POST | `/api/quizzes/generate` | `{ "document_id", "question_count?", "difficulty?" }` | `{ "quiz_id", "questions": [{ "id", "question", "options" }] }` |
| `submitQuiz` | POST | `/api/quizzes/{id}/submit` | `{ "answers": [{ "question_id", "selected_index" }] }` | `{ "score", "total_questions", "percentage", "awarded_xp", "results" }` |
| `getSecurityEvents` | GET | `/api/security/events` | — | `{ "events": [...] }` |
| `getSessions` | GET | `/api/security/sessions` | — | `{ "sessions": [...] }` |
| `revokeSession` | DELETE | `/api/security/sessions/{id}` | — | `{ "message" }` |
| `getSettings` | GET | `/api/settings` | — | Settings object |
| `updateSettings` | PUT | `/api/settings` | Partial settings fields | Updated settings |
| `updateProfile` | PATCH | `/api/auth/profile` | `{ "name" }` | Updated profile |
| `getDashboard` | GET | `/api/dashboard` | — | Dashboard object |
| `getProgress` | GET | `/api/progress` | — | XP, streak, activity and achievement data |
| `getProgressOverview` | GET | `/api/progress/overview` | — | XP, streak, study time and resource counts |
| `getOfflineLessons` | GET | `/api/offline/lessons` | — | `{ "lessons": [...] }` |
| `syncOfflineLessons` | POST | `/api/offline/lessons/sync` | `{ "lessons": [...] }` | `{ "lessons": [...] }` |
| `deleteOfflineLesson` | DELETE | `/api/offline/lessons/{client_id}` | — | `{ "deleted": true }` |
| `getDailyMotivation` | GET | `/api/motivation/daily` | — | Daily quote and challenge state |
| `register` | POST | `/api/auth/register` | `{ "name", "email", "password" }` | `{ "message" }` |
| `login` | POST | `/api/auth/login` | `{ "email", "password" }` | `{ "user": {...} }`; sets session cookie |
| `logout` | POST | `/api/auth/logout` | — | `{ "message" }`; invalidates session |
| `getAuthenticatedUser` | GET | `/api/auth/me` | — | `{ "user": {...} }` |
| `forgotPassword` | POST | `/api/auth/forgot-password` | `{ "email" }` | Generic `{ "message" }` |
| `resetPassword` | POST | `/api/auth/reset-password` | `{ "token", "password" }` | `{ "message" }` |
| `startGame` | POST | `/api/games/sessions` | `{ "game_type" }` | Server-issued game session |
| `flipGameCard` | POST | `/api/games/sessions/{id}/flip` | `{ "card_index" }` | Validated move and game state |
| `startFocusTimer` | POST | `/api/games/sessions/{id}/start` | — | Timer state |
| `pauseFocusTimer` | POST | `/api/games/sessions/{id}/pause` | — | Timer state with measured elapsed time |
| `resetFocusTimer` | POST | `/api/games/sessions/{id}/reset` | — | Reset timer state |
| `completeGame` | POST | `/api/games/sessions/{id}/complete` | `{ "answers", "elapsed_seconds" }` | Server-graded result and XP |
