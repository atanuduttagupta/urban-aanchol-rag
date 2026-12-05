"""Database access for audit-actor lookups."""

from typing import Any


class AuditRepository:
    """Reads audit-principal information using a caller-owned connection.

    The repository deliberately does not create or close database connections.
    Callers can therefore perform audit lookups and business writes within the
    same transaction.
    """

    def __init__(self, connection: Any) -> None:
        if connection is None:
            raise ValueError("connection is required")
        self._connection = connection

    def get_active_system_actor_id(self) -> int:
        """Return the active SYSTEM actor ID.

        Raises:
            RuntimeError: If the database has no active SYSTEM audit actor.
        """
        query = """
            SELECT actor_id
            FROM audit_actors
            WHERE actor_type = %s
              AND is_active = TRUE
        """

        with self._connection.cursor() as cursor:
            cursor.execute(query, ("SYSTEM",))
            row = cursor.fetchone()

        if row is None:
            raise RuntimeError(
                "No active SYSTEM audit actor exists in audit_actors"
            )

        actor_id = row[0]
        if isinstance(actor_id, bool) or not isinstance(actor_id, int):
            raise RuntimeError(
                "The active SYSTEM audit actor has an invalid actor_id"
            )
        if actor_id <= 0:
            raise RuntimeError(
                "The active SYSTEM audit actor has an invalid actor_id"
            )

        return actor_id
