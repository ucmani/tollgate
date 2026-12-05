import pytest
import tollgate.keys as keys
from tollgate.keys import get_db

def test_valid_key_verifies():
    key = keys.create_key("alice")
    assert keys.verify_key(key) == ("alice", 60)

def test_wrong_secret():
    assert keys.verify_key("alic") is None

def test_unknown_key_id():
    assert keys.verify_key("mk_deadbeef_whatever") is None

@pytest.mark.parametrize("token", [
    "",
    "garbage",
    "mk_",
    "mk_abc",
    "xx_abcd_secret",
])

def test_malformed_input(token):
    assert keys.verify_key(token) is None

def test_revoke_key():
    key = keys.create_key("alice")
    key_id = key.split("_", 2)[1]

    assert keys.verify_key(key) == ("alice", 60)
    keys.revoke_key(key_id)
    assert keys.verify_key(key) is None

def test_custom_rate_limit():
    key = keys.create_key("alice", 5)
    assert keys.verify_key(key) == ("alice", 5)

def test_hash_secret():
    assert keys.hash_secret("abc") == keys.hash_secret("abc")
    assert keys.hash_secret("abc") != keys.hash_secret("abd")
    assert len(keys.hash_secret("abc")) == 64
    assert keys.hash_secret("abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")


def test_secret_not_stored():
    import sqlite3
    key = keys.create_key("alice")
    _, key_id, secret = key.split("_", 2)

    with get_db() as db:
        row = db.execute("SELECT * FROM api_keys WHERE key_id = ?", (key_id,)).fetchone()

    assert row is not None
    assert all(secret not in str(value) for value in row)
    assert keys.hash_secret(secret) in row
