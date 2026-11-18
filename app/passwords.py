"""Argon2id for all new hashes, with one-way upgrade of milestone-1 hashes."""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)
# Unknown users still pay the Argon2 verification cost.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(stored: str, password: str) -> bool:
    if stored.startswith("scrypt$"):
        # Compatibility only: validate fixed historic parameters, never accept
        # attacker-controlled work factors. Successful login upgrades to Argon2id.
        try:
            _, n, r, p, salt, digest = stored.split("$")
            if (n, r, p) != ("16384", "8", "1"):
                return False
            computed = hashlib.scrypt(
                password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1,
            ).hex()
            return hmac.compare_digest(computed, digest)
        except (ValueError, TypeError):
            return False
    try:
        return hasher.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(stored: str) -> bool:
    return not stored.startswith("$argon2id$") or hasher.check_needs_rehash(stored)
