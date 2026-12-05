"""Immutable audit context for trusted application-side attribution."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuditContext:
    """Identifies the trusted principal responsible for a database operation.

    ``actor_id`` references ``audit_actors.actor_id``.
    ``executed_by`` references ``app_users.user_id`` and may be ``None`` for
    system-initiated operations.
    ``session_id`` references ``app_sessions.session_id`` and may be ``None``
    when the operation is not associated with an application session.

    Values must come from trusted application context, never directly from a
    client request or an LLM response.
    """

    actor_id: int
    executed_by: int | None = None
    session_id: int | None = None

    def __post_init__(self) -> None:
        self._validate_positive_id("actor_id", self.actor_id, required=True)
        self._validate_positive_id("executed_by", self.executed_by)
        self._validate_positive_id("session_id", self.session_id)

    @staticmethod
    def _validate_positive_id(
        field_name: str,
        value: int | None,
        *,
        required: bool = False,
    ) -> None:
        if value is None:
            if required:
                raise ValueError(f"{field_name} is required")
            return

        # bool is a subclass of int, but is not a valid database identifier.
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{field_name} must be an integer or None")

        if value <= 0:
            raise ValueError(f"{field_name} must be a positive integer")
