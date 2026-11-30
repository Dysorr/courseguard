import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    local_http: bool = False
    session_seconds: int = 3600
    csrf_seconds: int = 600

    def __post_init__(self):
        if not 60 <= self.session_seconds <= 86400:
            raise ValueError("Session lifetime must be between 60 and 86400 seconds.")
        if self.local_http and os.getenv("PERMITLAB_ENV") == "production":
            raise ValueError("Localhost HTTP mode is forbidden in production.")

    @classmethod
    def from_env(cls):
        value = os.getenv("PERMITLAB_LOCAL_HTTP", "false")
        if value not in {"true", "false"}:
            raise ValueError("PERMITLAB_LOCAL_HTTP must be true or false.")
        return cls(local_http=value == "true",
                   session_seconds=int(os.getenv("PERMITLAB_SESSION_SECONDS", "3600")))

    @property
    def secure(self):
        return not self.local_http

    def cookie(self, suffix):
        return f"{'__Host-' if self.secure else ''}permitlab_{suffix}"
