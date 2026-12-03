"""Logged-in API client for tests. Uses the loopback host the server allows."""

import os

from fastapi.testclient import TestClient


def open_client() -> TestClient:
    os.environ["AISDO_COOKIE_SECURE"] = "0"
    from app.main import _admin_token, app
    client = TestClient(app, base_url="http://127.0.0.1", headers={"Origin": "http://127.0.0.1"})
    response = client.post("/api/auth/login", json={"token": _admin_token})
    if response.status_code != 200:
        raise RuntimeError(response.text)
    return client
