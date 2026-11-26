
"""PostgreSQL repository for application users."""

from psycopg import Connection

from backend.app.auth.models import AppUser

USER_COLUMNS = """
    user_id,
    user_type,
    display_name,
    email,
    phone_number,
    password_hash,
    is_active,
    created_at,
    created_by,
    created_executed_by,
    created_session_id,
    updated_at,
    updated_by,
    updated_executed_by,
    updated_session_id,
    attribute1,
    attribute2,
    attribute3,
    attribute4,
    attribute5
"""

USER_DATA_FIELDS = (
    "user_type",
    "display_name",
    "email",
    "phone_number",
    "password_hash",
)


def user_from_row(row: tuple) -> AppUser:
    """Convert a database row into an AppUser."""
    return AppUser(*row)


class PostgresUserRepository:
    """Database operations for application users."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def create_user(
        self,
        user_data: dict[str, str | None],
    ) -> AppUser:
        invalid_fields = set(user_data) - set(USER_DATA_FIELDS)

        if invalid_fields:
            raise ValueError("Invalid user creation fields.")

        missing_fields = set(USER_DATA_FIELDS) - set(user_data)

        if missing_fields:
            raise ValueError("Missing required user creation fields.")

        columns = ", ".join(USER_DATA_FIELDS)
        placeholders = ", ".join(["%s"] * len(USER_DATA_FIELDS))
        values = tuple(user_data[field] for field in USER_DATA_FIELDS)

        sql = f"""
            INSERT INTO app_users ({columns})
            VALUES ({placeholders})
            RETURNING {USER_COLUMNS}
        """

        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(sql, values)
                row = cursor.fetchone()

        return user_from_row(row)

    def get_user_by_id(self, user_id: int) -> AppUser | None:
        sql = f"""
            SELECT {USER_COLUMNS}
            FROM app_users
            WHERE user_id = %s
        """

        with self.connection.cursor() as cursor:
            cursor.execute(sql, (user_id,))
            row = cursor.fetchone()

        if row is None:
            return None

        return user_from_row(row)

    def get_user_by_email(self, email: str) -> AppUser | None:
        sql = f"""
            SELECT {USER_COLUMNS}
            FROM app_users
            WHERE user_type = 'HUMAN'
              AND email = %s
        """

        with self.connection.cursor() as cursor:
            cursor.execute(sql, (email,))
            row = cursor.fetchone()

        if row is None:
            return None

        return user_from_row(row)

    def list_users(
        self,
        search: str | None = None,
        user_type: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[AppUser]:
        sql = f"""
            SELECT {USER_COLUMNS}
            FROM app_users
        """

        conditions: list[str] = []
        params: list = []

        if search:
            conditions.append(
                """
                (
                    display_name ILIKE %s
                    OR email ILIKE %s
                    OR phone_number ILIKE %s
                )
                """
            )
            search_pattern = f"%{search}%"
            params.extend([search_pattern] * 3)

        if user_type:
            conditions.append("user_type = %s")
            params.append(user_type)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        sql += """
            ORDER BY created_at DESC, user_id DESC
            LIMIT %s OFFSET %s
        """

        params.extend([limit, offset])

        with self.connection.cursor() as cursor:
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()

        return [user_from_row(row) for row in rows]

    def update_user_status(
        self,
        user_id: int,
        is_active: bool,
    ) -> AppUser | None:
        sql = f"""
            UPDATE app_users
            SET
                is_active = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = %s
            RETURNING {USER_COLUMNS}
        """

        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(sql, (is_active, user_id))
                row = cursor.fetchone()

                if row is not None and not is_active:
                    cursor.execute(
                        """
                        UPDATE app_sessions
                        SET
                            revoked_at = CURRENT_TIMESTAMP,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = %s
                          AND revoked_at IS NULL
                        """,
                        (user_id,),
                    )

        if row is None:
            return None

        return user_from_row(row)

    def update_password_hash(
        self,
        user_id: int,
        password_hash: str | None,
    ) -> AppUser | None:
        sql = f"""
            UPDATE app_users
            SET
                password_hash = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = %s
              AND user_type = 'HUMAN'
            RETURNING {USER_COLUMNS}
        """

        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute(sql, (password_hash, user_id))
                row = cursor.fetchone()

                if row is not None:
                    cursor.execute(
                        """
                        UPDATE app_sessions
                        SET
                            revoked_at = CURRENT_TIMESTAMP,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = %s
                          AND revoked_at IS NULL
                        """,
                        (user_id,),
                    )

        if row is None:
            return None

        return user_from_row(row)

