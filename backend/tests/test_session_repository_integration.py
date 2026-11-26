
"""Integration tests for the PostgreSQL application session repository."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from psycopg.errors import CheckViolation

from backend.app.auth.session_repository import PostgresSessionRepository
from backend.app.auth.user_repository import PostgresUserRepository
from backend.app.database.connection import get_database_connection


class RollbackTestTransaction(Exception):
    pass


@pytest.fixture
def isolated_repository():
    connection = get_database_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_name = 'app_users'
                          AND column_name = 'phone_number'
                    ),
                    EXISTS (
                        SELECT 1
                        FROM information_schema.tables
                        WHERE table_name = 'app_sessions'
                    )
                """
            )
            contact_migration_applied, session_table_exists = (
                cursor.fetchone()
            )

        if not contact_migration_applied:
            pytest.skip(
                "Migration 033 is pending; app_users.phone_number "
                "does not exist."
            )

        if not session_table_exists:
            pytest.skip(
                "Migration 031 is pending; app_sessions "
                "does not exist."
            )

        try:
            with connection.transaction():
                repository = PostgresSessionRepository(connection)
                yield repository

                # Roll back every test write.
                raise RollbackTestTransaction()
        except RollbackTestTransaction:
            pass
    finally:
        connection.close()


def create_test_human(repository):
    user_repository = PostgresUserRepository(
        repository.connection
    )
    suffix = uuid4().hex[:12]

    return user_repository.create_user(
        {
            "user_type": "HUMAN",
            "display_name": f"Session Test User {suffix}",
            "email": f"session-{suffix}@example.com",
            "phone_number": "+919876543210",
            "password_hash": None,
        }
    )


def create_test_token_hash():
    return sha256(uuid4().bytes).hexdigest()


def test_create_session(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    token_hash = create_test_token_hash()
    expires_at = datetime.now(UTC) + timedelta(days=7)

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=token_hash,
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    assert session.session_id > 0
    assert session.user_id == user.user_id
    assert session.user_type == "HUMAN"
    assert session.token_hash == token_hash
    assert session.authentication_method == "LOCAL"
    assert session.expires_at == expires_at
    assert session.revoked_at is None
    assert session.created_at is not None
    assert session.updated_at is not None


def test_get_session_by_token_hash(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    token_hash = create_test_token_hash()
    expires_at = datetime.now(UTC) + timedelta(days=7)

    created = repository.create_session(
        user_id=user.user_id,
        token_hash=token_hash,
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    result = repository.get_session_by_token_hash(token_hash)

    assert result is not None
    assert result.session.session_id == created.session_id
    assert result.session.user_id == user.user_id
    assert result.session.token_hash == token_hash
    assert result.user_is_active is True


def test_revoke_session(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    token_hash = create_test_token_hash()

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=token_hash,
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    revoked = repository.revoke_session(session.session_id)

    assert revoked is True

    result = repository.get_session_by_token_hash(token_hash)

    assert result is not None
    assert result.session.revoked_at is not None


def test_revoke_all_user_sessions(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    expires_at = datetime.now(UTC) + timedelta(days=7)

    first = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    second = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    revoked_count = repository.revoke_all_user_sessions(
        user.user_id
    )

    assert revoked_count == 2

    first_result = repository.get_session_by_token_hash(
        first.token_hash
    )
    second_result = repository.get_session_by_token_hash(
        second.token_hash
    )

    assert first_result.session.revoked_at is not None
    assert second_result.session.revoked_at is not None


def test_create_session_rejects_inactive_user(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    user_repository = PostgresUserRepository(
        repository.connection
    )
    user_repository.update_user_status(user.user_id, False)

    with pytest.raises(
        ValueError,
        match="inactive or invalid HUMAN user",
    ):
        repository.create_session(
            user_id=user.user_id,
            token_hash=create_test_token_hash(),
            authentication_method="LOCAL",
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )


def test_update_last_activity(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    original_activity = session.last_activity_at

    updated = repository.update_last_activity(
        session.session_id
    )

    assert updated is True

    result = repository.get_session_by_token_hash(
        session.token_hash
    )

    assert result is not None
    assert result.session.last_activity_at >= original_activity


def test_update_last_activity_rejects_expired_session(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    # Age the session and expire it while preserving
    # the database constraint: expires_at > created_at.
    with repository.connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE app_sessions
            SET
                created_at = CURRENT_TIMESTAMP - INTERVAL '2 days',
                expires_at = CURRENT_TIMESTAMP - INTERVAL '1 minute'
            WHERE session_id = %s
            """,
            (session.session_id,),
        )

    updated = repository.update_last_activity(
        session.session_id
    )

    assert updated is False


def test_update_last_activity_rejects_revoked_session(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    repository.revoke_session(session.session_id)

    updated = repository.update_last_activity(
        session.session_id
    )

    assert updated is False


def test_multiple_simultaneous_sessions(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    expires_at = datetime.now(UTC) + timedelta(days=7)

    first = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    second = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    assert first.session_id != second.session_id

    first_result = repository.get_session_by_token_hash(
        first.token_hash
    )
    second_result = repository.get_session_by_token_hash(
        second.token_hash
    )

    assert first_result.session.revoked_at is None
    assert second_result.session.revoked_at is None
    assert first_result.session.user_id == second_result.session.user_id


def test_revoke_one_session_preserves_other_session(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    expires_at = datetime.now(UTC) + timedelta(days=7)

    first = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    second = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    assert repository.revoke_session(first.session_id) is True

    first_result = repository.get_session_by_token_hash(
        first.token_hash
    )
    second_result = repository.get_session_by_token_hash(
        second.token_hash
    )

    assert first_result.session.revoked_at is not None
    assert second_result.session.revoked_at is None


def test_duplicate_token_hash_is_rejected(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    token_hash = create_test_token_hash()
    expires_at = datetime.now(UTC) + timedelta(days=7)

    repository.create_session(
        user_id=user.user_id,
        token_hash=token_hash,
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    from psycopg.errors import UniqueViolation

    with pytest.raises(UniqueViolation):
        repository.create_session(
            user_id=user.user_id,
            token_hash=token_hash,
            authentication_method="LOCAL",
            expires_at=expires_at,
        )


def test_rotate_session(isolated_repository):
    repository = isolated_repository
    user = create_test_human(repository)

    old_token_hash = create_test_token_hash()
    new_token_hash = create_test_token_hash()

    original_expiry = datetime.now(UTC) + timedelta(days=3)

    original = repository.create_session(
        user_id=user.user_id,
        token_hash=old_token_hash,
        authentication_method="LOCAL",
        expires_at=original_expiry,
    )

    # Make the session older than 24 hours while keeping
    # its activity recent and its expiry in the future.
    with repository.connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE app_sessions
            SET created_at = CURRENT_TIMESTAMP - INTERVAL '25 hours'
            WHERE session_id = %s
            """,
            (original.session_id,),
        )

    replacement = repository.rotate_session(
        session_id=original.session_id,
        new_token_hash=new_token_hash,
    )

    assert replacement is not None
    assert replacement.session_id != original.session_id
    assert replacement.user_id == user.user_id
    assert replacement.token_hash == new_token_hash
    assert replacement.expires_at == original_expiry

    old_result = repository.get_session_by_token_hash(
        old_token_hash
    )
    new_result = repository.get_session_by_token_hash(
        new_token_hash
    )

    assert old_result.session.revoked_at is not None
    assert new_result.session.revoked_at is None
    assert new_result.session.expires_at == original_expiry


def test_rotate_session_rejects_recent_session(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    old_token_hash = create_test_token_hash()
    new_token_hash = create_test_token_hash()

    original = repository.create_session(
        user_id=user.user_id,
        token_hash=old_token_hash,
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    replacement = repository.rotate_session(
        session_id=original.session_id,
        new_token_hash=new_token_hash,
    )

    assert replacement is None

    old_result = repository.get_session_by_token_hash(
        old_token_hash
    )
    new_result = repository.get_session_by_token_hash(
        new_token_hash
    )

    assert old_result.session.revoked_at is None
    assert new_result is None


def test_rotate_session_rejects_idle_session(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    old_token_hash = create_test_token_hash()
    new_token_hash = create_test_token_hash()

    original = repository.create_session(
        user_id=user.user_id,
        token_hash=old_token_hash,
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    # Make the session older than 24 hours but idle
    # for more than 30 minutes.
    with repository.connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE app_sessions
            SET
                created_at = CURRENT_TIMESTAMP - INTERVAL '25 hours',
                last_activity_at = CURRENT_TIMESTAMP - INTERVAL '31 minutes'
            WHERE session_id = %s
            """,
            (original.session_id,),
        )

    replacement = repository.rotate_session(
        session_id=original.session_id,
        new_token_hash=new_token_hash,
    )

    assert replacement is None

    old_result = repository.get_session_by_token_hash(
        old_token_hash
    )
    new_result = repository.get_session_by_token_hash(
        new_token_hash
    )

    assert old_result.session.revoked_at is None
    assert new_result is None


def test_rotate_session_rejects_expired_session(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    old_token_hash = create_test_token_hash()
    new_token_hash = create_test_token_hash()

    original = repository.create_session(
        user_id=user.user_id,
        token_hash=old_token_hash,
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    # Make the session older than 24 hours and expired,
    # while keeping created_at earlier than expires_at.
    with repository.connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE app_sessions
            SET
                created_at = CURRENT_TIMESTAMP - INTERVAL '8 days',
                last_activity_at = CURRENT_TIMESTAMP - INTERVAL '5 minutes',
                expires_at = CURRENT_TIMESTAMP - INTERVAL '1 minute'
            WHERE session_id = %s
            """,
            (original.session_id,),
        )

    replacement = repository.rotate_session(
        session_id=original.session_id,
        new_token_hash=new_token_hash,
    )

    assert replacement is None

    old_result = repository.get_session_by_token_hash(
        old_token_hash
    )
    new_result = repository.get_session_by_token_hash(
        new_token_hash
    )

    assert old_result.session.revoked_at is None
    assert new_result is None


def test_rotate_session_rejects_inactive_user(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    old_token_hash = create_test_token_hash()
    new_token_hash = create_test_token_hash()

    original = repository.create_session(
        user_id=user.user_id,
        token_hash=old_token_hash,
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    user_repository = PostgresUserRepository(
        repository.connection
    )
    user_repository.update_user_status(user.user_id, False)

    replacement = repository.rotate_session(
        session_id=original.session_id,
        new_token_hash=new_token_hash,
    )

    assert replacement is None

    old_result = repository.get_session_by_token_hash(
        old_token_hash
    )
    new_result = repository.get_session_by_token_hash(
        new_token_hash
    )

    assert old_result.session.revoked_at is not None
    assert new_result is None


def test_deactivating_user_revokes_all_sessions(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    expires_at = datetime.now(UTC) + timedelta(days=7)

    first = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    second = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    user_repository = PostgresUserRepository(
        repository.connection
    )

    updated = user_repository.update_user_status(
        user.user_id,
        False,
    )

    assert updated is not None
    assert updated.is_active is False

    first_result = repository.get_session_by_token_hash(
        first.token_hash
    )
    second_result = repository.get_session_by_token_hash(
        second.token_hash
    )

    assert first_result.session.revoked_at is not None
    assert second_result.session.revoked_at is not None


def test_password_change_revokes_all_sessions(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    expires_at = datetime.now(UTC) + timedelta(days=7)

    first = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    second = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=expires_at,
    )

    user_repository = PostgresUserRepository(
        repository.connection
    )

    updated = user_repository.update_password_hash(
        user.user_id,
        "$argon2id$integration-test-new-password",
    )

    assert updated is not None
    assert updated.password_hash == (
        "$argon2id$integration-test-new-password"
    )

    first_result = repository.get_session_by_token_hash(
        first.token_hash
    )
    second_result = repository.get_session_by_token_hash(
        second.token_hash
    )

    assert first_result.session.revoked_at is not None
    assert second_result.session.revoked_at is not None


def test_deactivation_rolls_back_if_session_revocation_fails(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    # Temporarily prevent revocation for this user's sessions.
    constraint_name = f"test_prevent_revoke_{user.user_id}"

    with repository.connection.cursor() as cursor:
        cursor.execute(
            f"""
            ALTER TABLE app_sessions
            ADD CONSTRAINT {constraint_name}
            CHECK (
                user_id <> {user.user_id}
                OR revoked_at IS NULL
            )
            """
        )

    user_repository = PostgresUserRepository(
        repository.connection
    )

    with pytest.raises(CheckViolation):
        user_repository.update_user_status(
            user.user_id,
            False,
        )

    # The user update must have rolled back.
    updated_user = user_repository.get_user_by_id(
        user.user_id
    )
    assert updated_user.is_active is True

    # The original session must remain active.
    result = repository.get_session_by_token_hash(
        session.token_hash
    )
    assert result.session.revoked_at is None


def test_password_change_rolls_back_if_session_revocation_fails(
    isolated_repository,
):
    repository = isolated_repository
    user = create_test_human(repository)

    session = repository.create_session(
        user_id=user.user_id,
        token_hash=create_test_token_hash(),
        authentication_method="LOCAL",
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )

    constraint_name = f"test_prevent_password_revoke_{user.user_id}"

    with repository.connection.cursor() as cursor:
        cursor.execute(
            f"""
            ALTER TABLE app_sessions
            ADD CONSTRAINT {constraint_name}
            CHECK (
                user_id <> {user.user_id}
                OR revoked_at IS NULL
            )
            """
        )

    user_repository = PostgresUserRepository(
        repository.connection
    )

    new_password_hash = "$argon2id$integration-test-new-password"

    with pytest.raises(CheckViolation):
        user_repository.update_password_hash(
            user.user_id,
            new_password_hash,
        )

    # Password update must have rolled back.
    updated_user = user_repository.get_user_by_id(
        user.user_id
    )
    assert updated_user.password_hash is None

    # Original session must remain active.
    result = repository.get_session_by_token_hash(
        session.token_hash
    )
    assert result.session.revoked_at is None