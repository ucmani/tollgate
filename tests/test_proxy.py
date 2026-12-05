
from tollgate.config import get_settings
from tollgate.keys import create_key
import json

GOOD_BODY = {
    "model": "test-model",
    "messages": [{"role": "user", "content": "hi"}],
}

def test_no_key_is_401_and_never_reaches_upstream(fake_upstream, api):
    response = api.post(
        "/v1/chat/completions",
        json={"messages":[{"role":"user", "content":"hi"}]},
    )
    assert response.status_code == 401
    assert fake_upstream.requests == []

def auth_headers(owner="alice"):
    token = create_key(owner)
    return {"Authorization": f"Bearer {token}"}

def test_chat_non_stream_happy_path(fake_upstream, api):
    response = api.post("/v1/chat/completions", json=GOOD_BODY, headers=auth_headers())
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "hi"
    assert len(fake_upstream.requests) == 1

def test_upstream_gets_gateway_key_not_user_key(fake_upstream, api):
    headers = auth_headers()
    api.post("/v1/chat/completions", json=GOOD_BODY, headers=headers)

    sent = fake_upstream.requests[0]
    assert sent.headers["authorization"] == "Bearer test-upstream-key"
    assert sent.headers["authorization"] != headers["Authorization"]

def test_max_tokens_is_clamped_upstream(fake_upstream, api):
    body = {**GOOD_BODY, "max_tokens": 99999}
    api.post("/v1/chat/completions", json=body, headers=auth_headers())
    sent = fake_upstream.requests[0]
    sent_body = json.loads(sent.content)
    assert sent_body["max_tokens"] == get_settings().max_tokens_cap