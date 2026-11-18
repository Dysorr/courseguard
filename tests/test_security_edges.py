import time
from collections import deque

import pytest
from fastapi import HTTPException

from app.passwords import verify_password
from app.security import LoginLimiter


def test_ip_throttle_and_window_recovery(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    limiter = LoginLimiter()
    for index in range(20):
        limiter.check("shared-ip", f"account{index}")
    with pytest.raises(HTTPException) as error:
        limiter.check("shared-ip", "new-account")
    assert error.value.status_code == 429
    # A different IP is not blocked unless the same account hit its own limit.
    limiter.check("another-ip", "new-account")
    now[0] += 300
    limiter.check("shared-ip", "new-account")


def test_limiter_capacity_fails_closed():
    limiter = LoginLimiter()
    limiter.attempts = {f"bucket-{index}": deque([time.monotonic()]) for index in range(10000)}
    with pytest.raises(HTTPException) as error:
        limiter.check("another-ip", "another-account")
    assert error.value.status_code == 429


@pytest.mark.parametrize("stored", ["invalid", "scrypt$1$8$1$not-a-salt$not-a-digest", "$argon2id$broken"])
def test_corrupt_hash_fails_closed(stored):
    assert verify_password(stored, "incorrect") is False
