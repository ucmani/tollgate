
import hashlib
import sqlite3
import hmac
import time
import secrets

from tollgate.config import get_settings
from contextlib import contextmanager

@contextmanager
def get_db():
    conn = sqlite3.connect(get_settings().keys_db_path, timeout=5)
    try:
        with conn:
            yield conn
    finally:
        conn.close()

def init_db() -> None:
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                key_id TEXT PRIMARY KEY,
                key_hash TEXT NOT NULL,
                owner TEXT NOT NULL,
                rate_limit_per_min INTEGER NOT NULL DEFAULT 60,
                revoked INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            )
        """)
        db.execute("""
        CREATE TABLE IF NOT EXISTS usage_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            owner TEXT NOT NULL,
            created_at REAL NOT NULL,
            stream INTEGER NOT NULL,
            status INTEGER NOT NULL,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0
        )""")
        db.execute("""
        CREATE TABLE IF NOT EXISTS idempotency_keys (
            owner TEXT NOT NULL,
            key TEXT NOT NULL,
            request_hash TEXT NOT NULL,
            state TEXT NOT NULL,
            response_status INTEGER,
            response_body BLOB,
            content_type TEXT,
            created_at REAL NOT NULL,
            PRIMARY KEY (owner, key)
        )""")
        db.execute("""
        CREATE TABLE IF NOT EXISTS idempotency_keys (
            owner TEXT NOT NULL,
            key TEXT NOT NULL,
            request_hash TEXT NOT NULL,
            state TEXT NOT NULL,
            response_status INTEGER,
            response_body BLOB,
            content_type TEXT,
            created_at REAL NOT NULL,
            PRIMARY KEY (owner, key)
            )""")
        db.execute("""CREATE INDEX IF NOT EXISTS idx_usage_owner_time ON usage_events (owner, created_at)""")
        db.execute("PRAGMA journal_mode = WAL")

def hash_secret(secret: str) -> str:
    secret = str.encode(secret)
    return hashlib.sha256(secret).hexdigest()

def create_key(owner: str, rate_limit_per_min: int | None = None) -> str:
    key_id = secrets.token_hex(4)
    secret = secrets.token_urlsafe(32)
    created_at = time.time()
    if rate_limit_per_min is None:
        rate_limit_per_min = get_settings().default_rate_limit_per_min

    with get_db() as db:
        db.execute(
            """
            INSERT INTO api_keys
                (key_id, key_hash, owner, rate_limit_per_min, revoked, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (key_id, hash_secret(secret), owner, rate_limit_per_min, 0, created_at),
        )
    return f"mk_{key_id}_{secret}"

def verify_key(token: str) -> tuple[str,int] | None:
    parts = token.split("_", 2)
    if len(parts) != 3 or parts[0] != "mk":
        return None
    _, key_id, secret = parts

    with get_db() as db:
        row = db.execute(
            "SELECT key_hash, owner, rate_limit_per_min, revoked "
            "FROM api_keys WHERE key_id = ?",
            (key_id,),
        ).fetchone()

    if row is None:
        return None
    key_hash, owner, rate_limit_per_min, revoked = row

    if revoked:
        return None
    if not hmac.compare_digest(hash_secret(secret), key_hash):
        return None
    return owner, rate_limit_per_min

def revoke_key(key_id:str) -> None:
    with get_db() as db:
        db.execute("UPDATE api_keys SET revoked = 1 WHERE key_id = ?", (key_id,))

def record_usage(request_id, owner, stream, status, prompt_tokens, completion_tokens):
    with get_db() as db:
        db.execute(
            """
            INSERT INTO usage_events
                (request_id, owner, created_at, stream, status,
                 prompt_tokens, completion_tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request_id,
                owner,
                time.time(),
                int(stream),
                status,
                prompt_tokens,
                completion_tokens,
            ),
        )

def get_usage(owner: str) -> list[tuple]:
    with get_db() as db:
        return db.execute(
            """
            SELECT date(created_at, 'unixepoch') AS day,
                   COUNT(*) AS requests,
                   COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                   COALESCE(SUM(completion_tokens), 0) AS completion_tokens
            FROM usage_events
            WHERE owner = ?
            GROUP BY day
            ORDER BY day DESC
            """,
            (owner,),
        ).fetchall()

if __name__ == "__main__":
    init_db()
    init_db()
    print("keys.db is ready")
    print(hash_secret("ManiIsGoat"))
    print(hash_secret("ManiIsGoat"))
