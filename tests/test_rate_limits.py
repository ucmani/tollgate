import pytest

import tollgate.keys as keys
from tollgate.ratelimit import refill
from fastapi.testclient import TestClient


def test_refill_partial():
    assert refill(0, 0, 10, 0.05, 3) == pytest.approx(0.5)


def test_refill_one_token():
    assert refill(0, 0, 20, 0.05, 3) == pytest.approx(1.0)


def test_refill_is_capped_at_capacity():
    assert refill(0, 0, 1000, 0.05, 3) == pytest.approx(3)


def test_refill_adds_to_existing_tokens():
    assert refill(2, 0, 10, 0.05, 3) == pytest.approx(2.5)

def test_rate_limit_enforced(api):
    key = keys.create_key("test", 2)
    headers = {"Authorization": f"Bearer {key}"}

    first = api.get("/whoami", headers=headers)
    second = api.get("/whoami", headers=headers)
    third = api.get("/whoami", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert int(third.headers["Retry-After"]) > 0