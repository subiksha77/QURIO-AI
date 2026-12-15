import json
import sqlite3
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app import database, models
from backend.app.models import utcnow
from backend.app.security import sha256
from backend.main import create_app, hash_password, verify_password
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

def new_client(tmp_path):
    app = create_app(str(tmp_path / f"{uuid.uuid4()}.sqlite"))
    return TestClient(app)


def request_with_csrf(client, method, path, **kwargs):
    token = client.cookies.get("qurio_csrf")
    if not token:
        token = client.get("/api/auth/csrf").json()["csrf_token"]
    headers = kwargs.pop("headers", {})
    headers["X-CSRF-Token"] = token
    return client.request(method, path, headers=headers, **kwargs)


def register(client, name="Learner", email="learner@example.com"):
    response = request_with_csrf(
        client,
        "POST",
        "/api/auth/register",
        json={"name": name, "email": email, "password": "StrongPass1"},
    )
    assert response.status_code == 200
    return response


def login(client, email="learner@example.com"):
    return request_with_csrf(
        client,
        "POST",
        "/api/auth/login",
        json={"email": email, "password": "StrongPass1"},
    )


def test_password_hash_is_salted_and_verifiable():
    encoded = hash_password("StrongPass1")
    assert encoded != "StrongPass1"
    assert encoded != hash_password("StrongPass1")
    assert verify_password("StrongPass1", encoded)
    assert not verify_password("WrongPass1", encoded)


def test_registration_login_csrf_and_logout_invalidate_session(tmp_path):
    with new_client(tmp_path) as client:
        assert client.post("/api/auth/register", json={
            "name": "Learner",
            "email": "learner@example.com",
            "password": "StrongPass1",
        }).status_code == 403
        register(client)
        assert login(client).status_code == 200
        assert client.get("/api/auth/me").json()["email"] == "learner@example.com"
        token = client.cookies.get("qurio_csrf")
        response = client.post("/api/auth/logout", headers={"X-CSRF-Token": token})
        assert response.status_code == 200
        assert client.get("/api/auth/me").status_code == 401


def test_users_cannot_read_or_change_each_others_data(tmp_path):
    with new_client(tmp_path) as alice:
        register(alice, "Alice", "alice@example.com")
        assert login(alice, "alice@example.com").status_code == 200
        task = request_with_csrf(
            alice, "POST", "/api/tasks",
            json={"title": "Private task", "description": "", "due_date": None, "priority": "medium"},
        ).json()
        with new_client(tmp_path) as bob:
            register(bob, "Bob", "bob@example.com")
            assert login(bob, "bob@example.com").status_code == 200
            assert bob.get("/api/tasks").json()["tasks"] == []
            update = request_with_csrf(
                bob, "PUT", f"/api/tasks/{task['id']}",
                json={"title": "Stolen", "description": "", "due_date": None, "priority": "medium"},
            )
            delete = request_with_csrf(bob, "DELETE", f"/api/tasks/{task['id']}")
            assert update.status_code == 404
            assert delete.status_code == 404
        assert alice.get("/api/tasks").json()["tasks"][0]["title"] == "Private task"


def test_task_completion_awards_backend_xp_once_and_settings_persist(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        task = request_with_csrf(
            client, "POST", "/api/tasks",
            json={"title": "Review", "description": "", "due_date": None, "priority": "high"},
        ).json()
        update_data = {
            "title": "Review",
            "description": "",
            "due_date": None,
            "priority": "high",
            "completed": True,
        }
        assert request_with_csrf(client, "PUT", f"/api/tasks/{task['id']}", json=update_data).status_code == 200
        request_with_csrf(client, "PUT", f"/api/tasks/{task['id']}", json=update_data)
        pending_data = {**update_data, "completed": False}
        request_with_csrf(client, "PUT", f"/api/tasks/{task['id']}", json=pending_data)
        request_with_csrf(client, "PUT", f"/api/tasks/{task['id']}", json=update_data)
        assert client.get("/api/progress").json()["xp"] == 10
        with sqlite3.connect(client.app.state.db_path) as db:
            assert db.execute("SELECT SUM(minutes) FROM daily_activities").fetchone()[0] == 10
        settings = request_with_csrf(
            client, "PUT", "/api/settings", json={"daily_goal": 90, "theme": "light"}
        )
        assert settings.json()["daily_goal"] == 90
        assert client.get("/api/settings").json()["theme"] == "light"


def test_upload_rejects_unsupported_and_invalid_files(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        unsupported = request_with_csrf(
            client, "POST", "/api/documents/upload",
            files={"file": ("malware.exe", b"not a document", "application/octet-stream")},
        )
        invalid_pdf = request_with_csrf(
            client, "POST", "/api/documents/upload",
            files={"file": ("bad.pdf", b"%PDF-not really a pdf", "application/pdf")},
        )
        assert unsupported.status_code == 415
        assert invalid_pdf.status_code == 422


def test_quiz_grading_is_server_side_and_answer_key_is_not_exposed(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        document = request_with_csrf(
            client, "POST", "/api/documents/upload",
            files={"file": ("notes.txt", b"Photosynthesis uses light.", "text/plain")},
        ).json()
        quiz_id = str(uuid.uuid4())
        questions = [{
            "question": "Which process uses light?",
            "options": ["Respiration", "Photosynthesis", "Digestion", "Fermentation"],
            "correct_index": 1,
            "explanation": "The source describes photosynthesis.",
        }]
        db_path = client.app.state.db_path
        with sqlite3.connect(db_path) as db:
            user_id = db.execute("SELECT id FROM users WHERE email='learner@example.com'").fetchone()[0]
            import json

            db.execute(
                "INSERT INTO quizzes(id,user_id,document_id,questions_json,created_at) VALUES(?,?,?,?,?)",
                (quiz_id, user_id, document["id"], json.dumps(questions), "2026-01-01T00:00:00+00:00"),
            )
        result = request_with_csrf(
            client, "POST", f"/api/quizzes/{quiz_id}/submit", json={"answers": [1]}
        )
        assert result.status_code == 200
        assert result.json()["score"] == 1
        assert result.json()["results"][0]["correct_index"] == 1
        assert request_with_csrf(
            client, "POST", f"/api/quizzes/{quiz_id}/submit", json={"answers": [1]}
        ).status_code == 409


def test_game_score_is_calculated_by_backend_and_rewarded_once(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        session = request_with_csrf(
            client, "POST", "/api/games/sessions", json={"game_type": "quick"}
        ).json()
        assert len(session["questions"]) == 5
        assert all("correct_index" not in question and "answer" not in question for question in session["questions"])
        with sqlite3.connect(client.app.state.db_path) as db:
            import json

            challenge = json.loads(db.execute(
                "SELECT challenge_json FROM game_sessions WHERE id=?",
                (session["session_id"],),
            ).fetchone()[0])
        result = request_with_csrf(
            client,
            "POST",
            f"/api/games/sessions/{session['session_id']}/complete",
            json={"answers": challenge["answers"], "elapsed_seconds": 1},
        )
        assert result.status_code == 200
        assert result.json()["score"] == 5
        assert result.json()["xp_awarded"] == 25
        assert request_with_csrf(
            client,
            "POST",
            f"/api/games/sessions/{session['session_id']}/complete",
            json={"answers": challenge["answers"], "elapsed_seconds": 1},
        ).status_code == 409
        assert client.get("/api/progress").json()["xp"] == 25


def test_password_reset_invalidates_existing_sessions(tmp_path, monkeypatch):
    from backend import main

    delivered = []
    monkeypatch.setattr(main, "send_password_reset", lambda email, token: delivered.append(token) or True)
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        request = request_with_csrf(
            client, "POST", "/api/auth/forgot-password",
            json={"email": "learner@example.com"},
        )
        assert request.status_code == 200
        assert len(delivered) == 1
        response = request_with_csrf(
            client,
            "POST",
            "/api/auth/reset-password",
            json={"token": delivered[0], "password": "OtherStrong2"},
        )
        assert response.status_code == 200
        assert client.get("/api/auth/me").status_code == 401
        assert request_with_csrf(
            client, "POST", "/api/auth/login",
            json={"email": "learner@example.com", "password": "OtherStrong2"},
        ).status_code == 200


def test_memory_game_pairs_are_checked_by_server(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        session = request_with_csrf(
            client, "POST", "/api/games/sessions", json={"game_type": "memory"}
        ).json()
        with sqlite3.connect(client.app.state.db_path) as db:
            import json

            challenge = json.loads(db.execute(
                "SELECT challenge_json FROM game_sessions WHERE id=?",
                (session["session_id"],),
            ).fetchone()[0])
        positions = {}
        for index, value in enumerate(challenge["deck"]):
            positions.setdefault(value, []).append(index)
        final_result = None
        for pair in positions.values():
            request_with_csrf(
                client,
                "POST",
                f"/api/games/sessions/{session['session_id']}/flip",
                json={"card_index": pair[0]},
            )
            final_result = request_with_csrf(
                client,
                "POST",
                f"/api/games/sessions/{session['session_id']}/flip",
                json={"card_index": pair[1]},
            ).json()
        assert final_result["complete"]
        assert final_result["xp_awarded"] == 20
        assert client.get("/api/progress").json()["xp"] == 20


def test_allowed_upload_download_delete_and_owner_isolation(tmp_path):
    with new_client(tmp_path) as alice:
        register(alice, "Alice", "upload-alice@example.com")
        assert login(alice, "upload-alice@example.com").status_code == 200
        uploaded = request_with_csrf(
            alice,
            "POST",
            "/api/documents/upload",
            files={"file": ("allowed.txt", b"owner-private-study-content", "text/plain")},
        )
        assert uploaded.status_code == 200
        document_id = uploaded.json()["id"]
        downloaded = alice.get(f"/api/documents/{document_id}/download")
        assert downloaded.status_code == 200
        assert downloaded.content == b"owner-private-study-content"
        with new_client(tmp_path) as bob:
            register(bob, "Bob", "upload-bob@example.com")
            assert login(bob, "upload-bob@example.com").status_code == 200
            assert bob.get(f"/api/documents/{document_id}/download").status_code == 404
            assert bob.request("DELETE", f"/api/documents/{document_id}", headers={"X-CSRF-Token": bob.cookies.get("qurio_csrf")}).status_code == 404
        assert request_with_csrf(alice, "DELETE", f"/api/documents/{document_id}").status_code == 200
        assert alice.get("/api/documents").json()["documents"] == []


def test_missing_ai_credentials_fail_gracefully(tmp_path):
    import os

    old_key = os.environ.pop("LLM_API_KEY", None)
    old_openai = os.environ.pop("OPENAI_API_KEY", None)
    try:
        with new_client(tmp_path) as client:
            register(client)
            login(client)
            response = request_with_csrf(
                client,
                "POST",
                "/api/agent/chat",
                json={"message": "Explain photosynthesis.", "document_id": None, "history": []},
            )
            assert response.status_code == 503
            assert "LLM_API_KEY" in response.json()["detail"]
    finally:
        if old_key is not None:
            os.environ["LLM_API_KEY"] = old_key
        if old_openai is not None:
            os.environ["OPENAI_API_KEY"] = old_openai


def test_ai_chat_uses_configured_openai_compatible_provider_and_document_context(tmp_path, monkeypatch):
    import backend.main as backend_main

    monkeypatch.setenv("LLM_API_KEY", "test-provider-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://provider.example/v1/")

    captured = {}

    class ProviderResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return json.dumps({
                "choices": [{"message": {"content": "The document explains cellular respiration."}}],
            }).encode()

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return ProviderResponse()

    monkeypatch.setattr(backend_main, "urlopen", fake_urlopen)
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        uploaded = request_with_csrf(
            client,
            "POST",
            "/api/documents/upload",
            files={"file": ("biology.txt", b"Cellular respiration converts glucose into usable energy.")},
        )
        assert uploaded.status_code == 200
        response = request_with_csrf(
            client,
            "POST",
            "/api/agent/chat",
            json={
                "message": "Summarise the key ideas",
                "document_id": uploaded.json()["id"],
                "history": [],
            },
        )

    assert response.status_code == 200
    assert response.json()["answer"] == "The document explains cellular respiration."
    assert response.json()["sources"] == [{"filename": "biology.txt"}]
    assert captured["url"] == "https://provider.example/v1/chat/completions"
    assert captured["authorization"] == "Bearer test-provider-key"
    assert captured["body"]["model"] == "test-model"
    assert "Cellular respiration converts glucose" in captured["body"]["messages"][0]["content"]
    assert captured["timeout"] == 30


def test_ai_provider_failure_is_sanitized(tmp_path, monkeypatch):
    import backend.main as backend_main

    monkeypatch.setenv("LLM_API_KEY", "test-provider-key")
    monkeypatch.setattr(
        backend_main,
        "urlopen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(TimeoutError("sensitive provider detail")),
    )
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        response = request_with_csrf(
            client,
            "POST",
            "/api/agent/chat",
            json={"message": "Explain photosynthesis.", "document_id": None, "history": []},
        )

    assert response.status_code == 502
    assert response.json()["detail"] == "The AI provider is unavailable or returned an invalid response."
    assert "sensitive provider detail" not in response.text


def test_ai_routes_generate_summaries_notes_and_quizzes_from_owned_document(tmp_path, monkeypatch):
    import backend.main as backend_main

    monkeypatch.setenv("LLM_API_KEY", "test-provider-key")

    class ProviderResponse:
        def __init__(self, content):
            self.content = content

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return json.dumps({
                "choices": [{"message": {"content": self.content}}],
            }).encode()

    def fake_urlopen(request, timeout):
        request_body = json.loads(request.data)
        if request_body.get("response_format") == {"type": "json_object"}:
            content = json.dumps({
                "questions": [{
                    "question": "What does cellular respiration produce?",
                    "options": ["Usable energy", "Water only", "Protein", "Sunlight"],
                    "correct_index": 0,
                    "explanation": "It releases usable energy from glucose.",
                }],
            })
        else:
            content = "Study material summary and notes."
        return ProviderResponse(content)

    monkeypatch.setattr(backend_main, "urlopen", fake_urlopen)
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        uploaded = request_with_csrf(
            client,
            "POST",
            "/api/documents/upload",
            files={"file": ("biology.txt", b"Cellular respiration converts glucose into usable energy.")},
        )
        document_id = uploaded.json()["id"]

        summary = request_with_csrf(client, "POST", f"/api/agent/analyze/{document_id}")
        generated_notes = request_with_csrf(
            client, "POST", "/api/notes/generate", json={"document_id": document_id}
        )
        quiz_response = request_with_csrf(
            client, "POST", "/api/quizzes/generate", json={"document_id": document_id}
        )

        assert summary.status_code == 200
        assert summary.json()["summary"] == "Study material summary and notes."
        assert generated_notes.status_code == 200
        assert generated_notes.json()["content"] == "Study material summary and notes."
        assert any(note["id"] == generated_notes.json()["id"] for note in client.get("/api/notes").json()["notes"])
        assert quiz_response.status_code == 200
        quiz = quiz_response.json()
        assert quiz["questions"][0]["question"] == "What does cellular respiration produce?"
        assert "correct_index" not in quiz["questions"][0]
        submitted = request_with_csrf(
            client,
            "POST",
            f"/api/quizzes/{quiz['quiz_id']}/submit",
            json={"answers": [0]},
        )
        assert submitted.status_code == 200
        assert submitted.json()["score"] == 1
        assert submitted.json()["percent"] == 100
        assert submitted.json()["results"][0]["explanation"] == "It releases usable energy from glucose."


def test_expired_session_is_rejected(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        with sqlite3.connect(client.app.state.db_path) as db:
            db.execute("UPDATE sessions SET expires_at='2000-01-01T00:00:00+00:00'")
        assert client.get("/api/auth/me").status_code == 401


def test_security_events_and_resources_are_user_scoped(tmp_path):
    with new_client(tmp_path) as client:
        register(client)
        login(client)
        assert client.get("/api/security/events").status_code == 200
        assert client.get("/api/dashboard").json()["user"]["email"] == "learner@example.com"
