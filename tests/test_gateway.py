import pytest
import conftest
from fastapi.testclient import TestClient
from tollgate.proxy import  validate_body
from tollgate.config import get_settings
import tollgate.keys as keys

from fastapi.exceptions import HTTPException

def auth(key: str) -> dict:
    return {"Authorization": f"Bearer {key}"}

def test_health_needs_no_key(api):
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_whoami_without_header_is_401(api):
    response = api.get("/whoami")
    assert response.status_code == 401

def test_whoami_with_correct_key_is_200(api):
    key = keys.create_key("alice")
    response = api.get("/whoami", headers=auth(key))
    assert response.status_code == 200
    assert response.json()["owner"] == "alice"

def test_whoami_with_wrong_key_is_401(api):
    key = "test"
    response = api.get("/whoami", headers=auth(key))
    assert response.status_code == 401

def test_whoami_does_not_leak_hash(api):
    key = keys.create_key("alice")
    body = api.get("/whoami", headers=auth(key))
    assert "key_hash" not in body.json()
    assert key not in body.json()

def test_revoked_key_is_rejected_immediately(api):
    key = keys.create_key("alice")
    key_id = key.split("_",2)[1]
    response = api.get("/whoami", headers=auth(key))
    assert response.status_code == 200
    keys.revoke_key(key_id)
    response = api.get("/whoami", headers=auth(key))
    assert response.status_code == 401

@pytest.mark.parametrize("header", ["", "Bearer", "Bearer ", "garbage"])
def test_broken_headers_are_401(header, api):
    response = api.get("/whoami", headers={"Authorization": f"{header}"})
    assert response.status_code == 401

def test_with_request_id(api):
    headers = {"X-Request-ID":"abc123"}
    header_100 = {"X-Request-ID":"a"*100}
    response = api.get("/health", headers=headers)
    returned = response.headers["X-Request-ID"]
    assert response.headers["X-Request-Id"] == "abc123"
    response = api.get("/health", headers=header_100)
    assert 0 < len(returned) <= 64

@pytest.mark.parametrize("bad_body", [None, [], {}, {"bad_body": "hi"}])
def test_validate_body_rejects_bad_body(bad_body):
    with pytest.raises(HTTPException) as exc:
        validate_body(bad_body)
    assert exc.value.status_code == 400

GOOD_MESSAGES = [{"role": "user", "content": "hi"}]


@pytest.mark.parametrize("bad", ["abc", 0, -5, True, 1.5])
def test_validate_body_rejects_bad_max_tokens(bad):
    with pytest.raises(HTTPException) as exc:
        validate_body({"messages": GOOD_MESSAGES, "max_tokens": bad})
    assert exc.value.status_code == 400


def test_validate_body_defaults_missing_max_tokens():
    result = validate_body({"messages": GOOD_MESSAGES})
    assert result["max_tokens"] == get_settings().default_max_tokens


def test_validate_body_clamps_large_max_tokens():
    result = validate_body({"messages": GOOD_MESSAGES, "max_tokens": 99999})
    assert result["max_tokens"] == get_settings().max_tokens_cap