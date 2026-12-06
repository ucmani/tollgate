from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from tollgate import auth
from tollgate.config import get_settings
from tollgate.keys import create_key, init_db
from tollgate.main import app


@pytest.fixture(autouse=True)
def settings_env(tmp_path, monkeypatch):
    monkeypatch.setenv("KEYS_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("UPSTREAM_URL", "http://fake")
    monkeypatch.setenv("UPSTREAM_API_KEY", "test-upstream-key")
    get_settings.cache_clear()
    init_db()
    auth.limiter.reset()
    yield
    get_settings.cache_clear()


@pytest.fixture
def fake_upstream():
    fake = SimpleNamespace(requests=[], respond=None)

    def default_respond(request):
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "hi"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 3},
            },
        )

    fake.respond = default_respond
    return fake


@pytest.fixture
def api(fake_upstream):

    def handler(request):
        fake_upstream.requests.append(request)
        return fake_upstream.respond(request)

    with TestClient(app) as client:
        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        yield client


@pytest.fixture
def auth_headers():
    token = create_key("alice")
    return {"Authorization": f"Bearer {token}"}