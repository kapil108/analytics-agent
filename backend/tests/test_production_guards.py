"""Guards that matter once the app is exposed beyond a laptop."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import auth
from app.core import security
from app.core.config import settings
from app.main import create_app


@pytest.fixture()
def client():
    auth._failures.clear()
    yield TestClient(create_app())
    auth._failures.clear()


def _headers(username: str = "admin") -> dict:
    return {"Authorization": f"Bearer {security.issue_token(username)}"}


def test_an_oversized_message_is_rejected_before_the_model(client):
    response = client.post("/chat", json={"message": "x" * 2001}, headers=_headers())
    assert response.status_code == 422


def test_an_empty_message_is_rejected(client):
    response = client.post("/chat", json={"message": ""}, headers=_headers())
    assert response.status_code == 422


def test_repeated_wrong_passwords_lock_the_username(client):
    for _ in range(auth.MAX_FAILURES):
        assert client.post("/auth/login", json={"username": "admin", "password": "nope"}
                           ).status_code == 401
    locked = client.post("/auth/login", json={"username": "admin",
                                              "password": settings.bootstrap_admin_password})
    assert locked.status_code == 429


def test_production_refuses_default_secrets(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "bootstrap_admin_password", "admin123")
    with pytest.raises(RuntimeError, match="BOOTSTRAP_ADMIN_PASSWORD"):
        with TestClient(create_app()):
            pass
