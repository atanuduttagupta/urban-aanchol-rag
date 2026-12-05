
"""PostgreSQL repository for application sessions."""
from datetime import datetime, timedelta

from psycopg import Connection

from backend.app.audit import AuditContext
from backend.app.auth.session_models import (
    Session,
    SessionValidationRecord,
)

SESSION_COLUMNS = """
    session_id,
    user_id,
    user_type,
    token_hash,
    authentication_method,
    last_activity_at,
    expires_at,
    revoked_at,
    created_at,
    created_by,
    created_executed_by,
    created_session_id,
    updated_at,
    updated_by,
    updated_executed_by,
    updated_session_id
"""


def session_from_row(row: tuple) -> Session:
    """Convert a database row into a Session."""
    return Session(*row)


def session_validation_record_from_row(
    row: tuple,
) -> SessionValidationRecord:
    """Convert a joined database row into a validation record."""
    session = Session(*row[:-1])
    user_is_active = row[-1]

    return SessionValidationRecord(
        session=session,
        user_is_active=user_is_active,
    )


class PostgresSessionRepository:
    """Database operations for application sessions."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def create_session(
        self,
        user_id: int,
        token_hash: str,
        authentication_method: str,
        expires_at: datetime,
        *,
        audit_context: AuditContext,
    ) -> Session:
        """Create a new session for an active HUMAN user."""
        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT user_type, is_active
                    FROM app_users
                    WHERE user_id = %s
                    FOR UPDATE
                    """,
                    (user_id,),
                )
                user_row = cursor.fetchone()

                if (
                    user_row is None
                    or user_row[0] != "HUMAN"
                    or not user_row[1]
                ):
                    raise ValueError(
                        "Cannot create a session for an "
                        "inactive or invalid HUMAN user."
                    )

                cursor.execute(
                    f"""
                    INSERT INTO app_sessions (
                        user_id,
                        token_hash,
                        authentication_method,
                        expires_at,
                        created_by,
                        created_executed_by,
                        created_session_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING {SESSION_COLUMNS}
                    """,
                    (
                        user_id,
                        token_hash,
                        authentication_method,
                        expires_at,
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                    ),
                )
                row = cursor.fetchone()

        return session_from_row(row)

    def get_session_by_token_hash(
        self,
        token_hash: str,
    ) -> SessionValidationRecord | None:
        """Retrieve a session and its associated user's active status."""
        sql = f"""
            SELECT
                {", ".join(
                    f"s.{column.strip()}"
                    for column in SESSION_COLUMNS.split(",")
                )},
                u.is_active
            FROM app_sessions AS s
            JOIN app_users AS u
              ON u.user_id = s.user_id
             AND u.user_type = s.user_type
            WHERE s.token_hash = %s
        """

        with self.connection.cursor() as cursor:
            cursor.execute(sql, (token_hash,))
            row = cursor.fetchone()

        if row is None:
            return None

        return session_validation_record_from_row(row)

    def update_last_activity(
        self,
        session_id: int,
        *,
        audit_context: AuditContext,
    ) -> bool:
        """Update activity for an active, unexpired session."""
        sql = """
            UPDATE app_sessions
            SET
                last_activity_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                updated_by = %s,
                updated_executed_by = %s,
                updated_session_id = %s
            WHERE session_id = %s
              AND revoked_at IS NULL
              AND expires_at > CURRENT_TIMESTAMP
        """

        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(
                    sql,
                    (
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                        session_id,
                    ),
                )
                return cursor.rowcount == 1

    def revoke_session(
        self,
        session_id: int,
        *,
        audit_context: AuditContext,
    ) -> bool:
        """Revoke one active session."""
        sql = """
            UPDATE app_sessions
            SET
                revoked_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                updated_by = %s,
                updated_executed_by = %s,
                updated_session_id = %s
            WHERE session_id = %s
              AND revoked_at IS NULL
        """

        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(
                    sql,
                    (
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                        session_id,
                    ),
                )
                return cursor.rowcount == 1

    def revoke_all_user_sessions(
        self,
        user_id: int,
        *,
        audit_context: AuditContext,
    ) -> int:
        """Revoke all active sessions belonging to a user."""
        sql = """
            UPDATE app_sessions
            SET
                revoked_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                updated_by = %s,
                updated_executed_by = %s,
                updated_session_id = %s
            WHERE user_id = %s
              AND revoked_at IS NULL
        """

        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(
                    sql,
                    (
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                        user_id,
                    ),
                )
                return cursor.rowcount

    def rotate_session(
        self,
        session_id: int,
        new_token_hash: str,
        *,
        audit_context: AuditContext,
    ) -> Session | None:
        """Atomically rotate an eligible HUMAN session."""
        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT user_id, user_type, is_active
                    FROM app_users
                    WHERE user_id = (
                        SELECT user_id
                        FROM app_sessions
                        WHERE session_id = %s
                    )
                    FOR UPDATE
                    """,
                    (session_id,),
                )
                user_row = cursor.fetchone()

                if user_row is None:
                    return None

                user_id, user_type, user_is_active = user_row
                if user_type != "HUMAN" or not user_is_active:
                    return None

                cursor.execute(
                    """
                    SELECT
                        user_id,
                        user_type,
                        token_hash,
                        authentication_method,
                        expires_at,
                        revoked_at,
                        created_at,
                        last_activity_at
                    FROM app_sessions
                    WHERE session_id = %s
                    FOR UPDATE
                    """,
                    (session_id,),
                )
                row = cursor.fetchone()

                if row is None:
                    return None

                (
                    session_user_id,
                    session_user_type,
                    _old_token_hash,
                    authentication_method,
                    expires_at,
                    revoked_at,
                    created_at,
                    last_activity_at,
                ) = row

                cursor.execute(
                    """
                    SELECT clock_timestamp()
                    """
                )
                now = cursor.fetchone()[0]

                if (
                    user_type != "HUMAN"
                    or session_user_type != "HUMAN"
                    or session_user_id != user_id
                    or not user_is_active
                    or revoked_at is not None
                    or expires_at <= now
                    or last_activity_at <= now - timedelta(minutes=30)
                    or created_at > now - timedelta(hours=24)
                ):
                    return None

                cursor.execute(
                    """
                    INSERT INTO app_sessions (
                        user_id,
                        user_type,
                        token_hash,
                        authentication_method,
                        last_activity_at,
                        expires_at,
                        created_by,
                        created_executed_by,
                        created_session_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING
                        session_id,
                        user_id,
                        user_type,
                        token_hash,
                        authentication_method,
                        last_activity_at,
                        expires_at,
                        revoked_at,
                        created_at,
                        created_by,
                        created_executed_by,
                        created_session_id,
                        updated_at,
                        updated_by,
                        updated_executed_by,
                        updated_session_id
                    """,
                    (
                        user_id,
                        "HUMAN",
                        new_token_hash,
                        authentication_method,
                        now,
                        expires_at,
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                    ),
                )
                replacement_row = cursor.fetchone()

                cursor.execute(
                    """
                    UPDATE app_sessions
                    SET
                        revoked_at = clock_timestamp(),
                        updated_at = clock_timestamp(),
                        updated_by = %s,
                        updated_executed_by = %s,
                        updated_session_id = %s
                    WHERE session_id = %s
                      AND revoked_at IS NULL
                    """,
                    (
                        audit_context.actor_id,
                        audit_context.executed_by,
                        audit_context.session_id,
                        session_id,
                    ),
                )

                if cursor.rowcount != 1:
                    raise RuntimeError(
                        "Original session could not be revoked."
                    )

                return session_from_row(replacement_row)

