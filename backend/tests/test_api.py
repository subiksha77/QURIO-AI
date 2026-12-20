import json
from datetime import timedelta
from pathlib import Path

import pytest
import pymupdf

from backend.app import database, models
from backend.app.models import utcnow
from backend.app.security import sha256
from conftest import csrf_headers, signed_in_client


def test_documented_launcher_is_the_canonical_app():
    from backend.app.main import app as canonical_app
    from backend.main import app as launcher_app

    assert launcher_app is canonical_app
    assert not hasattr(__import__("backend.main", fromlist=["create_app"]), "create_app")
    paths = canonical_app.openapi()["paths"]
    assert "/api/planner/tasks" in paths
    assert "/api/agents/tasks" in paths
    assert "/api/tasks" not in paths
    assert "/api/agent/traces" not in paths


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

    challenge = client.get("/api/motivation/daily").json()["challenge"]
    assert challenge["description"] == "Complete one study task today."
    assert challenge["completed"] is False
    assert client.post("/api/motivation/challenge/complete", json={
        "challenge_id": challenge["id"],
    }, headers=headers).status_code == 409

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
    assert client.get("/api/progress/overview").json()["xp"] == 20
    assert client.put(f"/api/planner/tasks/{task_id}", json={
        "completed": True,
        "status": "completed",
    }, headers=headers).status_code == 200
    assert client.get("/api/progress/overview").json()["xp"] == 20
    assert client.get("/api/motivation/daily").json()["challenge"]["completed"] is True
    assert client.get("/api/dashboard").json()["challenge_completed"] is True
    assert client.get("/api/dashboard").json()["counts"]["pending_tasks"] == 0
    progress = client.get("/api/progress").json()
    assert progress["weekly_minutes"][-1] >= 0
    assert len(progress["weekly_activity"]) == 7
    assert isinstance(progress["achievements"], list)

    response = client.get("/api/settings")
    assert response.status_code == 200
    assert client.put("/api/settings", json={"daily_study_target": 45}, headers=headers).json()["daily_study_target"] == 45

    daily = client.get("/api/motivation/daily").json()
    challenge_id = daily["challenge"]["id"]
    complete = client.post("/api/motivation/challenge/complete", json={
        "challenge_id": challenge_id,
    }, headers=headers)
    assert complete.status_code == 200
    assert complete.json()["awarded_xp"] == 0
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
    assert client.get("/api/games", headers=headers).json()["games"] == [
        "quick", "scramble", "number", "memory", "focus",
    ]
    game_id = game.json()["id"]
    assert client.post(f"/api/games/sessions/{game_id}/submit", json={
        "score": 1,
        "idempotency_key": "memory-completion-0001",
        "details": {"moves": 12, "seconds": 37},
    }, headers=headers).status_code == 404
    assert client.get("/api/games/sessions").json()["best_scores"] == {}
    invalid_game = client.post("/api/games/sessions", json={"game_type": "unknown"}, headers=headers)
    assert invalid_game.status_code == 422

    other = client.__class__(client.app)
    with other:
        other_headers = signed_in_client(other, "other@example.com")
        assert other.get("/api/planner/tasks").json()["tasks"] == []
        assert other.put(f"/api/planner/tasks/{task_id}", json={"completed": False}, headers=other_headers).status_code == 404
        assert other.delete(f"/api/planner/{plan_id}", headers=other_headers).status_code == 404
        assert other.post(f"/api/games/sessions/{game_id}/complete", json={}, headers=other_headers).status_code == 404
        assert other.get("/api/progress/overview").json()["xp"] == 0

    assert client.get("/api/planner/tasks").json()["tasks"][0]["completed"] is True
    assert client.get("/api/progress/overview").json()["xp"] == 30
    assert client.delete(f"/api/planner/{plan_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/planner/tasks/{task_id}", headers=headers).status_code == 200


def test_offline_lessons_sync_is_idempotent_and_user_scoped(client):
    headers = signed_in_client(client, "offline@example.com")
    lesson = {
        "client_id": "offline-lesson-001",
        "title": "Photosynthesis",
        "content": "Plants use light energy to make sugars.",
        "language": "en",
    }

    synced = client.post("/api/offline/lessons/sync", json={"lessons": [lesson]}, headers=headers)
    assert synced.status_code == 200
    assert synced.json()["lessons"][0]["client_id"] == lesson["client_id"]
    assert client.post("/api/offline/lessons/sync", json={"lessons": [lesson]}, headers=headers).status_code == 200
    assert len(client.get("/api/offline/lessons").json()["lessons"]) == 1

    other = client.__class__(client.app)
    with other:
        other_headers = signed_in_client(other, "offline-other@example.com")
        assert other.get("/api/offline/lessons").json()["lessons"] == []
        assert other.delete(
            f"/api/offline/lessons/{lesson['client_id']}",
            headers=other_headers,
        ).status_code == 404

    assert client.delete(f"/api/offline/lessons/{lesson['client_id']}", headers=headers).status_code == 200
    assert client.get("/api/offline/lessons").json()["lessons"] == []
    assert client.post("/api/offline/lessons/sync", json={"lessons": [{
        **lesson,
        "content": "   ",
    }]}, headers=headers).status_code == 422


def test_focus_reward_uses_server_elapsed_time_and_pause_state(client, monkeypatch):
    headers = signed_in_client(client, "focus@example.com")
    clock = {"now": utcnow()}
    monkeypatch.setattr(models, "utcnow", lambda: clock["now"])

    session = client.post("/api/games/sessions", json={"game_type": "focus"}, headers=headers)
    assert session.status_code == 201
    session_id = session.json()["session_id"]
    assert client.post(f"/api/games/sessions/{session_id}/start", headers=headers).status_code == 200

    forged = client.post(f"/api/games/sessions/{session_id}/complete", json={
        "answers": [],
        "elapsed_seconds": 25 * 60,
    }, headers=headers)
    assert forged.status_code == 422
    assert client.get("/api/progress/overview").json()["xp"] == 0

    clock["now"] += timedelta(minutes=10)
    paused = client.post(f"/api/games/sessions/{session_id}/pause", headers=headers)
    assert paused.status_code == 200
    assert paused.json()["elapsed_seconds"] >= 10 * 60

    clock["now"] += timedelta(minutes=14, seconds=59)
    short = client.post(f"/api/games/sessions/{session_id}/complete", json={
        "answers": [],
        "elapsed_seconds": 25 * 60,
    }, headers=headers)
    assert short.status_code == 422

    assert client.post(f"/api/games/sessions/{session_id}/start", headers=headers).status_code == 200
    clock["now"] += timedelta(seconds=1)
    short_after_resume = client.post(f"/api/games/sessions/{session_id}/complete", json={
        "answers": [],
        "elapsed_seconds": 25 * 60,
    }, headers=headers)
    assert short_after_resume.status_code == 422

    clock["now"] += timedelta(minutes=14, seconds=59)
    final_second = client.post(f"/api/games/sessions/{session_id}/complete", json={
        "answers": [],
        "elapsed_seconds": 0,
    }, headers=headers)
    assert final_second.status_code == 200
    assert final_second.json()["xp_awarded"] == 25
    assert client.get("/api/progress/overview").json()["xp"] == 25


def test_upload_size_limit_uses_backend_configuration(client, monkeypatch):
    headers = signed_in_client(client, "upload-limit@example.com")
    monkeypatch.setattr("backend.app.documents.config.MAX_UPLOAD_SIZE_MB", 1)

    response = client.post("/api/documents/upload", files={
        "file": ("large.txt", b"a" * (1024 * 1024 + 1), "text/plain"),
    }, headers=headers)
    assert response.status_code == 413


def test_scanned_pdf_ocr_reports_missing_engine_without_silent_failure(client, monkeypatch):
    headers = signed_in_client(client, "ocr@example.com")
    with pymupdf.open() as pdf:
        pdf.new_page()
        blank_pdf = pdf.tobytes()

    def unavailable_ocr(*_args, **_kwargs):
        raise RuntimeError("OCR engine unavailable")

    monkeypatch.setattr(pymupdf.Page, "get_textpage_ocr", unavailable_ocr)
    response = client.post("/api/documents/upload", files={
        "file": ("scanned.pdf", blank_pdf, "application/pdf"),
    }, headers=headers)
    assert response.status_code == 503
    assert "Tesseract OCR" in response.json()["detail"]


def test_s3_document_adapter_round_trips_only_for_owning_user(client, monkeypatch):
    from io import BytesIO

    stored = {}

    class FakeS3:
        def put_object(self, **kwargs):
            stored[(kwargs["Bucket"], kwargs["Key"])] = kwargs["Body"]

        def get_object(self, **kwargs):
            return {"Body": BytesIO(stored[(kwargs["Bucket"], kwargs["Key"])])}

        def delete_object(self, **kwargs):
            stored.pop((kwargs["Bucket"], kwargs["Key"]), None)

    monkeypatch.setattr("backend.app.storage.config.DOCUMENT_STORAGE_BACKEND", "s3")
    monkeypatch.setattr("backend.app.storage.config.S3_BUCKET", "qurio-test-private")
    monkeypatch.setattr("backend.app.storage.get_s3_client", lambda: FakeS3())
    headers = signed_in_client(client, "s3-owner@example.com")
    upload = client.post("/api/documents/upload", files={
        "file": ("lesson.txt", b"Private lesson text.", "text/plain"),
    }, headers=headers)
    assert upload.status_code == 201
    document_id = upload.json()["document"]["id"]
    assert len(stored) == 1
    object_key = next(iter(stored))[1]
    assert object_key.startswith("users/")

    download = client.get(f"/api/documents/{document_id}/download")
    assert download.status_code == 200
    assert download.content == b"Private lesson text."

    other = client.__class__(client.app)
    with other:
        signed_in_client(other, "s3-other@example.com")
        assert other.get(f"/api/documents/{document_id}/download").status_code == 404

    assert client.delete(f"/api/documents/{document_id}", headers=headers).status_code == 200
    assert stored == {}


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

    chat_prompts = []
    def fake_chat(messages, **kwargs):
        chat_prompts.append(messages)
        return "Grounded test response."
    monkeypatch.setattr("backend.app.routes.agents.call_llm", fake_chat)
    monkeypatch.setattr(
        "backend.app.routes.agents.retrieve_chunks",
        lambda *_args, **_kwargs: pytest.fail("No document retrieval is allowed without a selected document."),
    )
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

    chat = client.post("/api/agent/chat", json={
        "message": "Explain the document",
        "language": "ta",
        "learner_level": "beginner",
    }, headers=headers)
    assert chat.status_code == 200
    assert "Respond in Tamil" in chat_prompts[0][0]["content"]
    assert "Use plain language" in chat_prompts[0][0]["content"]
    assert chat.json()["conversation_id"]
    conversation_id = chat.json()["conversation_id"]
    followup = client.post("/api/agent/chat", json={
        "message": "Continue",
        "conversation_id": conversation_id,
        "language": "unsupported",
    }, headers=headers)
    assert followup.status_code == 422
    followup = client.post("/api/agent/chat", json={
        "message": "Continue",
        "conversation_id": conversation_id,
        "language": "hi",
        "learner_level": "advanced",
    }, headers=headers)
    assert followup.status_code == 200
    history = client.get("/api/agent/history").json()["messages"]
    assert any(item["conversation_id"] == conversation_id for item in history)
    assert client.post(f"/api/agent/analyze/{document_id}", json={}, headers=headers).status_code == 200

    note = client.post("/api/notes/generate", json={"document_id": document_id}, headers=headers)
    assert note.status_code == 201
    note_id = note.json()["id"]
    assert client.get("/api/notes").status_code == 200
    assert client.get(f"/api/notes/{note_id}").status_code == 200
    assert client.put(f"/api/notes/{note_id}", json={"title": "Updated notes"}, headers=headers).status_code == 200
    assert client.get(f"/api/notes/{note_id}/export").text.startswith("# Revision notes")

    manual_note = client.post("/api/notes", json={
        "title": "My revision note",
        "content": "Important concept",
        "document_id": document_id,
    }, headers=headers)
    assert manual_note.status_code == 201
    manual_note_id = manual_note.json()["id"]
    assert client.post("/api/notes", json={
        "title": " ",
        "content": "Content",
    }, headers=headers).status_code == 422
    assert client.put(f"/api/notes/{manual_note_id}", json={
        "title": " ",
    }, headers=headers).status_code == 422
    cleared_note = client.put(f"/api/notes/{manual_note_id}", json={
        "document_id": None,
    }, headers=headers)
    assert cleared_note.status_code == 200
    assert cleared_note.json()["document_id"] is None

    generated = client.post("/api/quizzes/generate", json={"document_id": document_id}, headers=headers)
    assert generated.status_code == 201
    quiz_id = generated.json()["quiz_id"]
    public_questions = generated.json()["questions"]
    assert len(public_questions) == 5
    assert all(question.get("id") for question in public_questions)
    assert all(not {"correct_index", "correct_answer", "answer", "explanation"} & question.keys() for question in public_questions)
    assert client.get("/api/quizzes").status_code == 200
    assert client.get("/api/dashboard").json()["counts"]["quizzes"] == 1
    assert client.get(f"/api/quizzes/{quiz_id}").status_code == 200
    assert client.get("/api/quizzes/history").json()["quizzes"] == []

    answers = [{"question_id": question["id"], "selected_index": 2} for question in public_questions]
    wrong_question_ids = [{"question_id": "not-a-quiz-question", "selected_index": 2}] + answers[1:]
    assert client.post(f"/api/quizzes/{quiz_id}/submit", json={
        "answers": wrong_question_ids,
    }, headers=headers).status_code == 422
    assert client.post(f"/api/quizzes/{quiz_id}/submit", json={
        "answers": [2] * len(public_questions),
    }, headers=headers).status_code == 422
    boolean_answer = [{"question_id": public_questions[0]["id"], "selected_index": True}] + answers[1:]
    assert client.post(f"/api/quizzes/{quiz_id}/submit", json={
        "answers": boolean_answer,
    }, headers=headers).status_code == 422
    answers[0]["selected_index"] = None
    result = client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": answers}, headers=headers)
    assert result.status_code == 200
    assert result.json()["score"] == 4
    assert result.json()["total_questions"] == 5
    assert result.json()["percentage"] == 80
    assert "total" not in result.json()
    assert "percent" not in result.json()
    assert result.json()["awarded_xp"] == 15
    assert all(item["correct_index"] == 2 for item in result.json()["results"])
    assert result.json()["results"][0]["selected_index"] is None
    assert client.get("/api/quizzes/history").json()["quizzes"][0]["score"] == 4
    assert client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": answers}, headers=headers).status_code == 409

    traces = client.get("/api/agents/tasks").json()["tasks"]
    assert traces
    assert client.get("/api/agents/tasks").json().keys() == {"tasks"}
    assert client.get("/api/agent/traces").status_code == 404
    trace_id = traces[0]["task_id"]
    assert client.get(f"/api/agents/tasks/{trace_id}/trace").status_code == 200
    other = client.__class__(client.app)
    with other:
        other_headers = signed_in_client(other, "isolated@example.com")
        assert other.get(f"/api/quizzes/{quiz_id}").status_code == 404
        assert other.get(f"/api/notes/{note_id}").status_code == 404
        other_note = other.post("/api/notes", json={
            "title": "Private note",
            "content": "Private content",
        }, headers=other_headers)
        assert other_note.status_code == 201
        assert other.put(f"/api/notes/{other_note.json()['id']}", json={
            "document_id": document_id,
        }, headers=other_headers).status_code == 404
        assert other.post(f"/api/agent/analyze/{document_id}", json={}, headers=other_headers).status_code == 404
        assert other.delete(f"/api/documents/{document_id}", headers=other_headers).status_code == 404

    assert client.delete(f"/api/notes/{note_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/notes/{manual_note_id}", headers=headers).status_code == 200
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


def test_ghci_preferences_topic_analytics_and_comprehension_assessment(client, monkeypatch):
    headers = signed_in_client(client, "ghci@example.com")
    settings = client.put("/api/settings", json={
        "language": "ta",
        "learner_level": "beginner",
        "text_size": "18px",
        "high_contrast": True,
        "low_bandwidth": True,
    }, headers=headers)
    assert settings.status_code == 200
    assert settings.json()["language"] == "ta"
    assert settings.json()["learner_level"] == "beginner"
    assert settings.json()["text_size"] == "18px"
    assert settings.json()["high_contrast"] is True
    assert settings.json()["low_bandwidth"] is True

    upload = client.post("/api/documents/upload", files={
        "file": ("science.txt", "தமிழில் ஒரு புகைப்பட தொகுப்பு உதாரணம்.".encode("utf-8"), "text/plain"),
    }, headers=headers)
    assert upload.status_code == 201
    document_id = upload.json()["document"]["id"]

    questions = [{
        "question": "ஒளிச்சேர்க்கை என்றால் என்ன?",
        "options": ["A", "B", "C", "D"],
        "correct_index": 1,
        "explanation": "புகைப்பட தொகுப்பு ஒரு உயிரியல் செயல்முறை.",
    } for _ in range(2)]
    monkeypatch.setattr(
        "backend.app.routes.quizzes.call_llm",
        lambda messages, **kwargs: json.dumps({"questions": questions}),
    )
    generated = client.post("/api/quizzes/generate", json={
        "document_id": document_id,
        "question_count": 2,
        "difficulty": "easy",
        "topic": "Photosynthesis",
        "language": "ta",
    }, headers=headers)
    assert generated.status_code == 201
    quiz_id = generated.json()["quiz_id"]
    answers = [{
        "question_id": question["id"],
        "selected_index": 1,
    } for question in generated.json()["questions"]]
    submitted = client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": answers}, headers=headers)
    assert submitted.status_code == 200
    assert submitted.json()["score"] == 2

    topic_progress = client.get("/api/progress/topics")
    assert topic_progress.status_code == 200
    topic = next(item for item in topic_progress.json()["topics"] if item["topic"] == "Photosynthesis")
    assert topic["attempts"] == 1
    assert topic["correct_answers"] == 2
    assert topic["total_answers"] == 2
    assert topic["accuracy"] == 100

    pre_generated = client.post("/api/quizzes/generate", json={
        "document_id": document_id,
        "question_count": 2,
        "topic": "Photosynthesis",
        "language": "ta",
    }, headers=headers)
    assert pre_generated.status_code == 201
    pre_quiz_id = pre_generated.json()["quiz_id"]
    pre_answers = [{
        "question_id": question["id"],
        "selected_index": 0,
    } for question in pre_generated.json()["questions"]]
    pre_submitted = client.post(f"/api/quizzes/{pre_quiz_id}/submit", json={"answers": pre_answers}, headers=headers)
    assert pre_submitted.status_code == 200
    pre_assessment = client.post("/api/learning/assessments", json={
        "quiz_id": pre_quiz_id,
        "document_id": document_id,
        "topic": "Photosynthesis",
        "stage": "pre",
    }, headers=headers)
    assert pre_assessment.status_code == 201

    post_assessment = client.post("/api/learning/assessments", json={
        "quiz_id": quiz_id,
        "document_id": document_id,
        "topic": "Photosynthesis",
        "stage": "post",
    }, headers=headers)
    assert post_assessment.status_code == 201
    assert post_assessment.json()["percentage"] == 100
    assessments = client.get("/api/learning/assessments")
    assert assessments.status_code == 200
    paired = next(
        item for item in assessments.json()["paired_improvements"]
        if item["topic"] == "Photosynthesis"
    )
    assert paired["pre_percentage"] == 0
    assert paired["post_percentage"] == 100
    assert paired["improvement_percentage_points"] == 100


def test_indian_language_text_extraction_fixtures(client):
    headers = signed_in_client(client, "india-language@example.com")
    for filename in ("photosynthesis_tamil.txt", "photosynthesis_hindi.txt"):
        fixture = Path(__file__).parent / "fixtures" / filename
        upload = client.post("/api/documents/upload", files={
            "file": (filename, fixture.read_bytes(), "text/plain"),
        }, headers=headers)
        assert upload.status_code == 201
        assert upload.json()["document"]["filename"] == filename
    documents = client.get("/api/documents").json()["documents"]
    assert len(documents) == 2


def test_ai_status_and_selected_document_source_references(client, monkeypatch):
    headers = signed_in_client(client, "retrieval@example.com")
    upload = client.post("/api/documents/upload", files={
        "file": ("science.txt", b"Photosynthesis uses light, water and carbon dioxide.", "text/plain"),
    }, headers=headers)
    assert upload.status_code == 201
    document_id = upload.json()["document"]["id"]

    monkeypatch.setattr("backend.app.routes.agents.call_llm", lambda messages, **kwargs: "Photosynthesis uses light.")
    chat = client.post("/api/agent/chat", json={
        "message": "What does photosynthesis use?",
        "document_id": document_id,
        "language": "en",
        "learner_level": "beginner",
    }, headers=headers)
    assert chat.status_code == 200
    assert chat.json()["sources"]
    assert chat.json()["sources"][0]["filename"] == "science.txt"
    assert chat.json()["sources"][0]["retrieval_type"] == "lexical"

    status = client.get("/api/ai/status")
    assert status.status_code == 200
    assert status.json()["configured"] is False
    assert "provider" in status.json()


def test_frontend_origins_include_localhost_and_loopback(client):
    from backend.app import config

    assert "http://localhost:5500" in config.FRONTEND_ORIGINS
    assert "http://127.0.0.1:5500" in config.FRONTEND_ORIGINS
