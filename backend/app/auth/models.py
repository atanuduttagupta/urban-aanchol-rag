
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AppUser:
    user_id: int
    user_type: str
    display_name: str
    email: str | None
    phone_number: str | None
    password_hash: str | None
    is_active: bool
    created_at: datetime
    created_by: int | None
    created_executed_by: int | None
    created_session_id: int | None
    updated_at: datetime
    updated_by: int | None
    updated_executed_by: int | None
    updated_session_id: int | None
    attribute1: str | None
    attribute2: str | None
    attribute3: str | None
    attribute4: str | None
    attribute5: str | None
