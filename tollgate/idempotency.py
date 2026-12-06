import hashlib
import json
from dataclasses import dataclass
import time
from tollgate.config import get_settings
from tollgate.keys import get_db


def fingerprint(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()

@dataclass
class Claim:
    kind: str
    status: int | None = None
    body: bytes | None = None
    content_type: str | None = None

def begin(owner: str, key: str, request_hash: str) -> Claim:
    settings = get_settings()
    now = time.time()
    with get_db() as db:
        # Stage 1: forget expired or abandoned claims for this key
        db.execute(
            """
            DELETE FROM idempotency_keys
            WHERE owner = ? AND key = ?
              AND ((state = 'done' AND created_at < ?)
                   OR (state = 'in_progress' AND created_at < ?))
            """,
            (
                owner,
                key,
                now - settings.idempotency_ttl_s,
                now - (settings.request_timeout_s + 30),
            ),
        )

        # Stage 2: try to claim the key
        cursor = db.execute(
            """
            INSERT INTO idempotency_keys
                (owner, key, request_hash, state, created_at)
            VALUES (?, ?, ?, 'in_progress', ?)
            ON CONFLICT(owner, key) DO NOTHING
            """,
            (owner, key, request_hash, now),
        )
        if cursor.rowcount == 1:
            return Claim(kind="new")

        # Stage 3: someone already holds it, so look at what they stored
        row = db.execute(
            """
            SELECT request_hash, state, response_status, response_body, content_type
            FROM idempotency_keys WHERE owner = ? AND key = ?
            """,
            (owner, key),
        ).fetchone()

    stored_hash, state, status, body, content_type = row
    if stored_hash != request_hash:
        return Claim(kind="mismatch")
    if state == "done":
        return Claim(kind="replay", status=status, body=body, content_type=content_type)
    return Claim(kind="in_progress")

def complete(owner: str, key: str, status: int, body: bytes, content_type: str | None) -> None:
    with get_db() as db:
        db.execute(
            """
            UPDATE idempotency_keys
            SET state = 'done', response_status = ?, response_body = ?, content_type = ?
            WHERE owner = ? AND key = ?
            """,
            (status, body, content_type, owner, key),
        )

def abandon(owner: str, key: str) -> None:
    with get_db() as db:
        db.execute(
            """
            DELETE FROM idempotency_keys WHERE owner = ? AND key = ?""",
            (owner, key),
        )

def purge_expired() -> int:
    settings = get_settings()
    now = time.time()
    with get_db() as db:
        cursor = db.execute(
            """
            DELETE FROM idempotency_keys 
            WHERE (state = "done" AND created_at < ?)
                OR (state = 'in_progress' AND created_at < ?)
            """,
            (now - settings.idempotency_ttl_s, now - (settings.request_timeout_s + 30)),
        )
        return cursor.rowcount
