import json
import sqlite3
import uuid

from fastapi.testclient import TestClient

from backend.main import create_app, hash_password, verify_password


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
