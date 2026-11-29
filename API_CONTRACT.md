# QURIO AI API Contract

This file is the shared frontend/backend integration contract. Response field names marked as flexible are compatibility aliases supported by the frontend.

## Base URL

`http://127.0.0.1:8000`

## Error format

All non-2xx responses should return JSON:

```json
{
  "detail": "Human-readable error message"
}
```

An alternative `message` field is accepted by the frontend.

## Endpoints

| Method | Path | Request | Success response |
|---|---|---|---|
| GET | `/api/health` | None | Any 2xx JSON response |
| POST | `/api/documents/upload` | `multipart/form-data`, field `file` | Document object or JSON confirmation |
| GET | `/api/documents` | None | Array, or `{ "documents": [...] }` |
| DELETE | `/api/documents/{id}` | None | 2xx confirmation |
| POST | `/api/agent/analyze/{id}` | JSON object (confirmed by team) | Analysis response |
| POST | `/api/agent/chat` | `{ "message": "string", "document_id": "id or null", "history": [...] }` | `{ "answer": "string", "sources": [] }` |
| GET | `/api/agent/traces` | None | Array, or `{ "traces": [...] }` |
| GET | `/api/notes` | None | Array, or `{ "notes": [...] }` |
| POST | `/api/notes/generate` | `{ "document_id": "id" }` | `{ "content": "markdown text" }` |
| GET | `/api/tasks` | None | Array, or `{ "tasks": [...] }` |
| POST | `/api/tasks` | `{ "title": "string", "description": "string", "due_date": "YYYY-MM-DD or null", "priority": "low|medium|high" }` | Task object |
| PUT | `/api/tasks/{id}` | Task fields; partial updates accepted | Task object |
| DELETE | `/api/tasks/{id}` | None | 2xx confirmation |
| POST | `/api/quizzes/generate` | `{ "document_id": "id" }` | `{ "questions": [...] }` |
| GET | `/api/security/events` | None | Array, or `{ "events": [...] }` |
| POST | `/api/auth/register` | `{ "name": "string", "email": "string", "password": "string" }` | 2xx response; optional `{ "message": "string" }` |
| POST | `/api/auth/login` | `{ "email": "string", "password": "string" }` | 2xx response; session through agreed secure cookie |
| POST | `/api/auth/logout` | None | 2xx response |
| GET | `/api/auth/me` | None | `{ "name": "string", "email": "string" }` or `{ "user": {...} }` |
| POST | `/api/auth/forgot-password` | `{ "email": "string" }` | 2xx response; optional `{ "message": "string" }` |

## Shared object shapes

### Document

```json
{
  "id": "string",
  "filename": "string",
  "file_type": "pdf",
  "created_at": "ISO-8601 timestamp",
  "status": "uploaded|processing|ready|failed"
}
```

### Agent trace event

```json
{
  "agent_name": "string",
  "description": "string",
  "timestamp": "ISO-8601 timestamp",
  "status": "pending|running|success|warning|failed",
  "duration_ms": 125
}
```

### Security event

```json
{
  "title": "string",
  "description": "string",
  "severity": "info|warning|high|critical",
  "type": "string",
  "created_at": "ISO-8601 timestamp"
}
```

### Quiz question

```json
{
  "question": "string",
  "options": ["A", "B", "C", "D"],
  "correct_index": 0,
  "explanation": "string"
}
```

Before backend implementation changes, both team members must update this document together.
