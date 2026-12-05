from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from tollgate.keys import verify_key
from tollgate.ratelimit import TokenBucketLimiter
import math

limiter =  TokenBucketLimiter()
bearer = HTTPBearer(auto_error=False)


def require_key(
        request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> tuple[str, int]:
    challenge = {"WWW-Authenticate": "Bearer"}
    if creds is None:
        raise HTTPException(status_code=401, detail="missing API key", headers=challenge)
    identity = verify_key(creds.credentials)
    if identity is None:
        raise HTTPException(status_code=401, detail="invalid API key", headers=challenge)
    owner, rate = identity
    request.state.owner = owner
    return owner, rate

def rate_limited(identity: tuple[str, int] = Depends(require_key)) -> tuple[str, int]:
    owner, limit = identity
    allowed, retry_after = limiter.allow(owner, limit)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="rate limit exceeded",
            headers={"Retry-After": str(math.ceil(retry_after))},
        )
    return identity