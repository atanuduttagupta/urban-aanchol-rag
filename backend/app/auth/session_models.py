
"""Data models for application sessions."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Session:
    session_id: int
    user_id: int
    user_type: str
    token_hash: str
    authentication_method: str
    last_activity_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    created_at: datetime
    created_by: int | None
    created_executed_by: int | None
    created_session_id: int | None
    updated_at: datetime
    updated_by: int | None
    updated_executed_by: int | None
    updated_session_id: int | None


@dataclass(frozen=True)
class SessionValidationRecord:
    session: Session
    user_is_active: bool