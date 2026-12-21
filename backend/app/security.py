"""Local session security (decision D20).

The backend is intended to run on loopback behind a launcher. Browser requests
must (a) come from an allowed Origin and (b) present the per-session bearer
token the launcher generates. Credentials are never persisted.
"""

from __future__ import annotations

import hmac
import secrets
from dataclasses import dataclass

DEV_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8765",
    "http://127.0.0.1:8765",
)


@dataclass(frozen=True)
class SessionSecurity:
    token: str
    allowed_origins: frozenset[str]

    @classmethod
    def create(
        cls,
        token: str | None = None,
        allowed_origins: list[str] | tuple[str, ...] | None = None,
    ) -> "SessionSecurity":
        origins = allowed_origins if allowed_origins is not None else DEV_ORIGINS
        return cls(
            token=token or secrets.token_urlsafe(32),
            allowed_origins=frozenset(origins),
        )

    def token_matches(self, presented: str | None) -> bool:
        if not presented:
            return False
        return hmac.compare_digest(presented, self.token)

    def origin_allowed(self, origin: str | None) -> bool:
        # Non-browser clients may omit Origin; the token is still required.
        if origin is None:
            return True
        return origin in self.allowed_origins