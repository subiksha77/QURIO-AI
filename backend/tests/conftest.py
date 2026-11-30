import atexit
import os
import shutil
import tempfile

import pytest
from fastapi.testclient import TestClient

_test_upload_dir = tempfile.mkdtemp(prefix="qurio-ai-tests-")
atexit.register(shutil.rmtree, _test_upload_dir, ignore_errors=True)

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./qurio-test.db"
os.environ["SECRET_KEY"] = "test-only-secret-key"
os.environ["FRONTEND_ORIGIN"] = "http://localhost:5500"
os.environ["UPLOAD_DIR"] = _test_upload_dir

from backend.app import database
from backend.app.main import app
from backend.app.security import _rate_buckets, _rate_lock


@pytest.fixture(autouse=True)
def reset_database():
    database.Base.metadata.drop_all(bind=database.engine)
    database.Base.metadata.create_all(bind=database.engine)
    with _rate_lock:
        _rate_buckets.clear()
    yield
    database.Base.metadata.drop_all(bind=database.engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def csrf_headers(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def signed_in_client(client, email="learner@example.com", password="StrongPass123"):
    headers = csrf_headers(client)
    response = client.post("/api/auth/register", json={
        "name": "Test Learner",
        "email": email,
        "password": password,
    }, headers=headers)
    assert response.status_code == 201
    response = client.post("/api/auth/login", json={
        "email": email,
        "password": password,
    }, headers=headers)
    assert response.status_code == 200
    return csrf_headers(client)

