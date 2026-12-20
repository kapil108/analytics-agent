"""Auth routes."""
from __future__ import annotations

import threading
import time

from fastapi import APIRouter, HTTPException

from ..core import security
from ..models import LoginRequest, TokenResponse

router = APIRouter(tags=["auth"])


# Brute-force guard: after MAX_FAILURES wrong passwords for a username, refuse further
# attempts for LOCKOUT_SECONDS. In memory, so it resets on restart; enough for one
# process, which is how this app is deployed.
MAX_FAILURES = 5
LOCKOUT_SECONDS = 300
_failures: dict[str, list[float]] = {}
_failures_lock = threading.Lock()


def _recent_failures(username: str, now: float) -> list[float]:
    return [t for t in _failures.get(username, []) if now - t < LOCKOUT_SECONDS]


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest) -> TokenResponse:
    key = body.username.strip().lower()
    now = time.monotonic()
    with _failures_lock:
        recent = _recent_failures(key, now)
        _failures[key] = recent
        if len(recent) >= MAX_FAILURES:
            raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")
    if not security.authenticate(body.username, body.password):
        with _failures_lock:
            _failures.setdefault(key, []).append(now)
        raise HTTPException(401, "Invalid username or password")
    with _failures_lock:
        _failures.pop(key, None)
    return TokenResponse(access_token=security.issue_token(body.username), username=body.username)
