import json
from datetime import timedelta

import pytest

from backend.app import database, models
from backend.app.models import utcnow
from backend.app.security import sha256
from conftest import csrf_headers, signed_in_client


def test_auth_csrf_rotation_logout_expiry_and_cors(client):
    assert client.get("/api/auth/me").status_code == 401
    initial_headers = csrf_headers(client)
    initial_cookie = client.cookies.get("qurio_session")
    response = client.post("/api/auth/register", json={
        "name": "Test Learner",
        "email": "auth@example.com",
        "password": "StrongPass123",
    })
    assert response.status_code == 403

    response = client.post("/api/auth/register", json={
        "name": "Test Learner",
        "email": "auth@example.com",
        "password": "StrongPass123",
    }, headers=initial_headers)
    assert response.status_code == 201
    response = client.post("/api/auth/login", json={
        "email": "auth@example.com",
        "password": "StrongPass123",
    }, headers=initial_headers)
    assert response.status_code == 200
    assert client.cookies.get("qurio_session") != initial_cookie
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=lax" in response.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").json()["user"]["email"] == "auth@example.com"

    live_headers = csrf_headers(client)
    response = client.post("/api/auth/logout", headers=live_headers)
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    signed_in_client(client, "expiry@example.com")
    token = client.cookies.get("qurio_session")
    with database.SessionLocal() as db:
        session = db.get(models.UserSession, sha256(token))
        session.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert client.get("/api/auth/me").status_code == 401

    preflight = client.options("/api/auth/csrf", headers={
        "Origin": "http://localhost:5500",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,x-csrf-token",
    })
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:5500"
    assert preflight.headers["access-control-allow-credentials"] == "true"


def test_user_scoped_tasks_settings_motivation_progress_and_games(client):
    headers = signed_in_client(client)
    assert client.get("/api/documents").status_code == 200

    plan = client.post("/api/planner", json={
        "title": "Weekly plan",
        "description": "Review the core material",
    }, headers=headers)
    assert plan.status_code == 201
    plan_id = plan.json()["id"]
    assert client.get("/api/planner").json()["plans"][0]["id"] == plan_id
    assert client.put(f"/api/planner/{plan_id}", json={
        "title": "Updated weekly plan",
        "description": "Review and practice",
    }, headers=headers).status_code == 200

    response = client.post("/api/planner/tasks", json={
        "title": "Review algebra",
        "description": "Complete the practice set",
        "due_date": None,
        "priority": "high",
    }, headers=headers)
    assert response.status_code == 201
    task_id = response.json()["id"]
    response = client.put(f"/api/planner/tasks/{task_id}", json={
        "completed": True,
        "status": "completed",
    }, headers=headers)
    assert response.status_code == 200
    assert response.json()["completed"] is True
    assert client.get("/api/progress/overview").json()["xp"] == 10

    response = client.get("/api/settings")
    assert response.status_code == 200
    assert client.put("/api/settings", json={"daily_study_target": 45}, headers=headers).json()["daily_study_target"] == 45

    daily = client.get("/api/motivation/daily").json()
    challenge_id = daily["challenge"]["id"]
    complete = client.post("/api/motivation/challenge/complete", json={
        "challenge_id": challenge_id,
    }, headers=headers)
    assert complete.status_code == 200
    assert complete.json()["awarded_xp"] == 10
    assert client.get("/api/motivation/daily").json()["challenge"]["completed"] is True
    assert client.post("/api/motivation/check-in", headers=headers).json()["awarded_xp"] == 10
    assert client.post("/api/motivation/check-in", headers=headers).json()["awarded_xp"] == 0
    assert client.get("/api/progress/streak").status_code == 200
    assert len(client.get("/api/progress/activity").json()["activity"]) == 7
    assert client.get("/api/progress/achievements").status_code == 200
    assert client.get("/api/security/events").status_code == 200
    assert client.get("/api/security/summary").status_code == 200

    game = client.post("/api/games/sessions", json={"game_type": "memory"}, headers=headers)
    assert game.status_code == 201
    submission = {
        "score": 1,
        "idempotency_key": "memory-completion-0001",
        "details": {"moves": 12, "seconds": 37},
    }
    game_id = game.json()["id"]
    result = client.post(f"/api/games/sessions/{game_id}/submit", json=submission, headers=headers)
    assert result.status_code == 200
    assert result.json()["score_validation"] == "client_reported_best_effort"
    assert result.json()["awarded_xp"] == 20
    assert client.post(f"/api/games/sessions/{game_id}/submit", json=submission, headers=headers).json() == result.json()
    assert client.get("/api/games/sessions").json()["best_scores"]["memory"] == 1
    invalid_game = client.post("/api/games/sessions", json={"game_type": "unknown"}, headers=headers)
    assert invalid_game.status_code == 422

    other = client.__class__(client.app)
    with other:
        other_headers = signed_in_client(other, "other@example.com")
        assert other.get("/api/planner/tasks").json()["tasks"] == []
        assert other.put(f"/api/planner/tasks/{task_id}", json={"completed": False}, headers=other_headers).status_code == 404
        assert other.delete(f"/api/planner/{plan_id}", headers=other_headers).status_code == 404
        assert other.post(f"/api/games/sessions/{game_id}/submit", json=submission, headers=other_headers).status_code == 404
        assert other.get("/api/progress/overview").json()["xp"] == 0

    assert client.get("/api/planner/tasks").json()["tasks"][0]["completed"] is True
    assert client.get("/api/progress/overview").json()["xp"] == 50
    assert client.delete(f"/api/planner/{plan_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/planner/tasks/{task_id}", headers=headers).status_code == 200


def test_document_agents_notes_and_server_scored_quiz(client, monkeypatch):
    headers = signed_in_client(client, "features@example.com")
    upload = client.post("/api/documents/upload", files={
        "file": ("study.txt", b"Photosynthesis converts light into chemical energy.", "text/plain"),
    }, headers=headers)
    assert upload.status_code == 201
    document_id = upload.json()["document"]["id"]
    assert client.get("/api/documents").json()["documents"][0]["id"] == document_id
    assert client.post("/api/documents/upload", files={
        "file": ("malware.exe", b"not supported", "application/octet-stream"),
    }, headers=headers).status_code == 415

    monkeypatch.setattr("backend.app.routes.agents.call_llm", lambda messages, **kwargs: "Grounded test response.")
    monkeypatch.setattr("backend.app.routes.notes.call_llm", lambda messages, **kwargs: "# Revision notes\n- Light energy")
    questions = [{
        "question": f"Question {index + 1}?",
        "options": ["A", "B", "C", "D"],
        "correct_index": 2,
        "explanation": "The source supports this answer.",
    } for index in range(5)]
    monkeypatch.setattr(
        "backend.app.routes.quizzes.call_llm",
        lambda messages, **kwargs: json.dumps({"questions": questions}),
    )

    chat = client.post("/api/agent/chat", json={"message": "Explain the document"}, headers=headers)
    assert chat.status_code == 200
    assert chat.json()["conversation_id"]
    conversation_id = chat.json()["conversation_id"]
    followup = client.post("/api/agent/chat", json={
        "message": "Continue",
        "conversation_id": conversation_id,
    }, headers=headers)
    assert followup.status_code == 200
    assert client.post(f"/api/agent/analyze/{document_id}", json={}, headers=headers).status_code == 200

    note = client.post("/api/notes/generate", json={"document_id": document_id}, headers=headers)
    assert note.status_code == 201
    note_id = note.json()["id"]
    assert client.get("/api/notes").status_code == 200
    assert client.get(f"/api/notes/{note_id}").status_code == 200
    assert client.put(f"/api/notes/{note_id}", json={"title": "Updated notes"}, headers=headers).status_code == 200
    assert client.get(f"/api/notes/{note_id}/export").text.startswith("# Revision notes")

    generated = client.post("/api/quizzes/generate", json={"document_id": document_id}, headers=headers)
    assert generated.status_code == 201
    quiz_id = generated.json()["quiz_id"]
    public_questions = generated.json()["questions"]
    assert len(public_questions) == 5
    assert all(not {"correct_index", "correct_answer", "answer", "explanation"} & question.keys() for question in public_questions)
    assert client.get("/api/quizzes").status_code == 200
    assert client.get(f"/api/quizzes/{quiz_id}").status_code == 200
    assert client.get("/api/quizzes/history").json()["quizzes"] == []

    answers = [{"question_id": question["id"], "selected_index": 2} for question in public_questions]
    result = client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": answers}, headers=headers)
    assert result.status_code == 200
    assert result.json()["score"] == 5
    assert result.json()["awarded_xp"] == 15
    assert all(item["correct_index"] == 2 for item in result.json()["results"])
    assert client.get("/api/quizzes/history").json()["quizzes"][0]["score"] == 5
    assert client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": answers}, headers=headers).status_code == 409

    traces = client.get("/api/agents/tasks").json()["tasks"]
    assert traces
    trace_id = traces[0]["task_id"]
    assert client.get(f"/api/agents/tasks/{trace_id}/trace").status_code == 200
    other = client.__class__(client.app)
    with other:
        other_headers = signed_in_client(other, "isolated@example.com")
        assert other.get(f"/api/quizzes/{quiz_id}").status_code == 404
        assert other.get(f"/api/notes/{note_id}").status_code == 404
        assert other.post(f"/api/agent/analyze/{document_id}", json={}, headers=other_headers).status_code == 404
        assert other.delete(f"/api/documents/{document_id}", headers=other_headers).status_code == 404

    assert client.delete(f"/api/notes/{note_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/documents/{document_id}", headers=headers).status_code == 200
    assert client.get("/api/progress/overview").json()["quizzes_completed"] == 1


def test_password_reset_revokes_sessions_and_unconfigured_email_is_explicit(client):
    headers = signed_in_client(client, "reset@example.com")
    response = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"}, headers=headers)
    assert response.status_code == 503

    raw_token = "test-reset-token-value-with-sufficient-entropy"
    with database.SessionLocal() as db:
        user = db.query(models.User).filter_by(email="reset@example.com").one()
        db.add(models.PasswordResetToken(
            user_id=user.id,
            token_hash=sha256(raw_token),
            expires_at=utcnow() + timedelta(minutes=10),
        ))
        db.commit()
    response = client.post("/api/auth/reset-password", json={
        "token": raw_token,
        "password": "NewStrongPass456",
    }, headers=csrf_headers(client))
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    login_headers = csrf_headers(client)
    assert client.post("/api/auth/login", json={
        "email": "reset@example.com",
        "password": "StrongPass123",
    }, headers=login_headers).status_code == 401
    assert client.post("/api/auth/login", json={
        "email": "reset@example.com",
        "password": "NewStrongPass456",
    }, headers=login_headers).status_code == 200
