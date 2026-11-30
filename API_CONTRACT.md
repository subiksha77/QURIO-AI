# QURIO AI API Contract

This contract describes the current FastAPI backend and the browser client in `frontend/js/api.js`. Both use the route paths and payloads below; no legacy task or agent-trace aliases are provided.

## Local development and sessions

- Serve the frontend at `http://localhost:5500` and the API at `http://localhost:8000`. Use `localhost` consistently, not `127.0.0.1`.
- Set `FRONTEND_ORIGIN=http://localhost:5500`. CORS allows this exact origin with credentials; wildcard credentialed origins are not used.
- The browser uses an opaque, server-side session in an `HttpOnly`, `SameSite=Lax`, `Path=/` cookie. `Secure` is enabled when `SESSION_COOKIE_SECURE=true` (set this in HTTPS deployments).
- Sessions have configurable idle and absolute expiration (`SESSION_IDLE_TIMEOUT_MINUTES`, `SESSION_MAX_AGE_HOURS`). Expired sessions are rejected and the expired cookie is cleared.
- `GET /api/auth/csrf` creates or retrieves the current pre-authentication/authentication session token, returning `{ "csrf_token": "..." }`. The client holds it in memory only and sends it in `X-CSRF-Token` on every `POST`, `PUT`, `PATCH`, and `DELETE`, including login and registration. The server validates the token against the corresponding session and rotates it on login.
- CORS allows credentials, the configured exact origin, and the required API methods and `Content-Type` / `X-CSRF-Token` headers.
- `Remember me` stores only the login email in browser local storage; it does not extend the session.

## Error format

Non-2xx API responses use JSON with a human-readable `detail` field. The frontend displays that detail and also accepts `message` for compatibility.

## Frontend API mapping

All paths are relative to `http://localhost:8000`. “None” means no JSON body. Multipart upload uses the `file` field. `QurioAPI` methods unwrap array responses for use by existing pages; the wire response shapes are shown here.

| Frontend method / feature | HTTP | Route | Request body | Success response |
|---|---:|---|---|---|
| CSRF bootstrap (internal) | GET | `/api/auth/csrf` | None | `{ "csrf_token": "string" }` |
| `health` | GET | `/api/health` | None | `{ "status": "ok" }` |
| `register(payload)` | POST | `/api/auth/register` | `{ "name": "string", "email": "string", "password": "string" }` | `{ "message": "Account created" }` |
| `login(payload)` | POST | `/api/auth/login` | `{ "email": "string", "password": "string" }` | `{ "user": User }`; sets/rotates session cookie |
| `logout()` | POST | `/api/auth/logout` | None | `{ "message": "Signed out" }`; expires cookie |
| `getAuthenticatedUser()` | GET | `/api/auth/me` | None | `{ "user": User }` |
| `forgotPassword(payload)` | POST | `/api/auth/forgot-password` | `{ "email": "string" }` | Generic non-enumerating `{ "message": "..." }`; returns `503` if email delivery is not configured |
| `resetPassword(payload)` | POST | `/api/auth/reset-password` | `{ "token": "string", "password": "string" }` | `{ "message": "Password reset successfully" }`; revokes active sessions |
| `listDocuments()` | GET | `/api/documents` | None | `{ "documents": [Document] }` |
| `uploadDocument(formData)` | POST | `/api/documents/upload` | Multipart `file` | `{ "document": Document }` |
| `deleteDocument(id)` | DELETE | `/api/documents/{id}` | None | `{ "message": "Document deleted" }` |
| `analyzeDocument(id, payload)` | POST | `/api/agent/analyze/{id}` | JSON object (defaults to `{}`) | `{ "document_id": "id", "analysis": "string" }` |
| `chat(payload)` | POST | `/api/agent/chat` | `{ "message": "string", "document_id": "id or null", "conversation_id": "id or null" }` | `{ "answer": "string", "sources": [Source], "conversation_id": "id" }` |
| `getTraces()` | GET | `/api/agents/tasks` | None | `{ "tasks": [AgentTrace] }` |
| `getAgentTaskTrace(id)` | GET | `/api/agents/tasks/{id}/trace` | None | `{ "task_id": "id", "trace": [AgentTrace] }` |
| `listNotes()` | GET | `/api/notes` | None | `{ "notes": [Note] }` |
| `generateNotes(payload)` | POST | `/api/notes/generate` | `{ "document_id": "id" }` | `{ "id": "id", "content": "markdown" }` |
| `listTasks()` | GET | `/api/planner/tasks` | None | `{ "tasks": [Task] }` |
| `createTask(payload)` | POST | `/api/planner/tasks` | `{ "title": "string", "description": "string", "due_date": "YYYY-MM-DD or null", "priority": "low\|medium\|high" }` | `Task` |
| `updateTask(id, payload)` | PUT | `/api/planner/tasks/{id}` | Mutable task fields only: `title`, `description`, `due_date`, `priority`, `completed`, `status` | `Task`; first completion awards server-calculated XP |
| `deleteTask(id)` | DELETE | `/api/planner/tasks/{id}` | None | `{ "message": "Task deleted" }` |
| `listQuizzes()` | GET | `/api/quizzes` | None | `{ "quizzes": [QuizSummary] }` |
| `generateQuiz(payload)` | POST | `/api/quizzes/generate` | `{ "document_id": "id", "question_count": 1..20, "difficulty": "easy\|medium\|hard" }` (`question_count` and `difficulty` have backend defaults) | `{ "quiz_id": "id", "questions": [PublicQuizQuestion] }` |
| `submitQuiz(id, answers)` | POST | `/api/quizzes/{id}/submit` | `{ "answers": [{ "question_id": "id", "selected_index": 0..3 or null }] }` | `{ "score": 0, "total_questions": 0, "percentage": 0, "awarded_xp": 15, "results": [SubmittedQuizResult] }` |
| `getSecurityEvents()` | GET | `/api/security/events` | None | `{ "events": [SecurityEvent] }` |
| `getSecuritySummary()` | GET | `/api/security/summary` | None | `{ "total_events": 0, "by_severity": {} }` |
| `getSettings()` | GET | `/api/settings` | None | `Settings` |
| `updateSettings(payload)` | PUT | `/api/settings` | Any mutable `Settings` fields | Updated `Settings` |
| `getProgressOverview()` | GET | `/api/progress/overview` | None | `ProgressOverview` |
| `getProgressStreak()` | GET | `/api/progress/streak` | None | `{ "current_streak": 0, "longest_streak": 0 }` |
| `getProgressAchievements()` | GET | `/api/progress/achievements` | None | `{ "achievements": [Achievement] }` |
| `getProgressActivity()` | GET | `/api/progress/activity` | None | `{ "activity": [{ "date": "YYYY-MM-DD", "minutes": 0 }] }` |
| `getDailyMotivation()` | GET | `/api/motivation/daily` | None | `{ "date": "YYYY-MM-DD", "quote": "string", "explanation": "string", "challenge": Challenge }` |
| `checkIn()` | POST | `/api/motivation/check-in` | None | `{ "checked_in": true, "awarded_xp": 0 or 10 }` |
| `completeChallenge(id)` | POST | `/api/motivation/challenge/complete` | `{ "challenge_id": "id" }` | `{ "completed": true, "challenge_id": "id", "awarded_xp": 0 or 10 }` |
| `createGameSession(type)` | POST | `/api/games/sessions` | `{ "game_type": "memory\|quick\|scramble\|focus\|number" }` | `{ "id": "id", "game_type": "string", "started_at": "ISO-8601", "score_validation": "client_reported_best_effort" }` |
| `submitGameSession(id, payload)` | POST | `/api/games/sessions/{id}/submit` | `{ "score": 0..10000, "idempotency_key": "string", "details": {} }` | `{ "session_id": "id", "game_type": "string", "score": 0, "awarded_xp": 0, "score_validation": "client_reported_best_effort" }` |
| `listGameSessions()` | GET | `/api/games/sessions` | None | `{ "sessions": [GameSession], "best_scores": {} }` |

Protected routes derive the user identity from the authenticated session, never from a client-supplied `user_id`. Records are scoped to their owner. Missing/expired authentication returns `401`; invalid CSRF or authorization returns `403` (ownership lookups may return `404` to avoid exposing another user's record).

## Data and trust boundaries

- `User`: `{ "id": "string", "name": "string", "email": "string", "created_at": "ISO-8601" }`.
- `Document`: `{ "id": "string", "filename": "string", "file_type": "pdf|docx|txt", "created_at": "ISO-8601", "status": "completed" }`.
- `Task`: `{ "id": "string", "title": "string", "description": "string", "due_date": "YYYY-MM-DD or null", "priority": "low|medium|high", "completed": false, "status": "pending|completed" }`.
- `PublicQuizQuestion`: `{ "id": "string", "question": "string", "options": ["A", "B", "C", "D"] }`. Never include the correct answer, `correct_index`, or explanations before submission.
- `SubmittedQuizResult`: `{ "question_id": "string", "is_correct": false, "correct_index": 1, "explanation": "string" }`. The server validates ownership, question IDs, completeness, and one-time submission, then scores and awards XP.
- `AgentTrace`: `{ "task_id": "string", "agent_name": "string", "description": "string", "timestamp": "ISO-8601", "status": "running|completed|failed", "duration_ms": 125 }`.
- `Settings`: `{ "display_name": "string", "theme": "dark|light", "daily_study_target": 60, "preferred_duration": 25, "difficulty": "easy|medium|hard", "notifications_enabled": true, "sound_enabled": true }`.
- `ProgressOverview`: `{ "xp": 0, "level": 1, "xp_in_level": 0, "xp_to_next_level": 100, "current_streak": 0, "longest_streak": 0, "today_minutes": 0, "daily_study_target": 60, "documents": 0, "notes": 0, "quizzes_completed": 0, "tasks_completed": 0 }`.
- `Achievement`: `{ "code": "string", "name": "string", "unlocked": false, "unlocked_at": "ISO-8601 or null" }`.
- `Challenge`: `{ "id": "string", "description": "string", "completed": false }`.
- `SecurityEvent`: `{ "title": "string", "description": "string", "severity": "info|warning|high|critical", "type": "string", "created_at": "ISO-8601" }`.

Games run in the browser. The client-reported score is **best-effort and not cheat-proof**; no server-issued verifiable game events exist. The server validates session ownership, score ranges, expiry, and one-time/idempotent submission, and is authoritative for XP/progress awards. Do not treat score details as proof of play.

## Implemented but not exposed by the current UI/client

Study-plan CRUD (`/api/planner`) and note detail/update/delete/export (`/api/notes/{id}`) have backend routes but no matching controls in the current frontend. Quiz detail/history routes exist for backend use but are not called by current pages. Do not add duplicate route aliases for these.

## Security and honest limitations

Authentication, server-side sessions, CSRF, exact-origin credentialed CORS, per-user ownership checks, input validation, upload size/type checks and safe generated file paths are implemented in the backend. Secrets are read from `backend/.env`; never commit that file. Authentication/sensitive-route rate limiting currently uses process-local memory, so production deployments with multiple workers need a shared rate-limit store.

AI chat, document analysis, note generation and quiz generation require a configured LLM provider and otherwise return `503`. Password reset returns `503` until the configured SendGrid credentials and sender are provided. The current backend is not claimed to have passed complete browser end-to-end testing until those runtime tests are executed.
