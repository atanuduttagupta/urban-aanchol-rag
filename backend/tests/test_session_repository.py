
"""Unit tests for the PostgreSQL application session repository."""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest

from backend.app.audit import AuditContext
from backend.app.auth.session_models import (
    Session,
    SessionValidationRecord,
)
from backend.app.auth.session_repository import (
    SESSION_COLUMNS,
    PostgresSessionRepository,
    session_from_row,
    session_validation_record_from_row,
)


AUDIT_CONTEXT = AuditContext(
    actor_id=101,
    executed_by=202,
    session_id=303,
)


@pytest.fixture
def repository():
    connection = MagicMock()
    repo = PostgresSessionRepository(connection)
    cursor = connection.cursor.return_value.__enter__.return_value
    return repo, connection, cursor


@pytest.fixture
def session_row():
    now = datetime.now(UTC)

    return (
        1,
        10,
        "HUMAN",
        "a" * 64,
        "LOCAL",
        now,
        now + timedelta(days=7),
        None,
        now,
        None,
        None,
        None,
        now,
        None,
        None,
        None,
    )


@pytest.fixture
def active_user_row():
    return ("HUMAN", True)


def test_session_from_row(session_row):
    session = session_from_row(session_row)

    assert isinstance(session, Session)
    assert session.session_id == 1
    assert session.user_id == 10
    assert session.user_type == "HUMAN"
    assert session.token_hash == "a" * 64


def test_session_validation_record_from_row(session_row):
    record = session_validation_record_from_row(
        (*session_row, True)
    )

    assert isinstance(record, SessionValidationRecord)
    assert record.session.session_id == 1
    assert record.user_is_active is True


def test_create_session(repository, session_row, active_user_row):
    repo, connection, cursor = repository
    cursor.fetchone.side_effect = [
        active_user_row,
        session_row,
    ]

    expires_at = session_row[6]

    session = repo.create_session(
        user_id=10,
        token_hash="a" * 64,
        authentication_method="LOCAL",
        expires_at=expires_at,
        audit_context=AUDIT_CONTEXT,
    )

    assert isinstance(session, Session)
    assert session.session_id == 1
    assert cursor.execute.call_count == 2

    user_sql, user_params = cursor.execute.call_args_list[0].args
    assert "FROM app_users" in user_sql
    assert "FOR UPDATE" in user_sql
    assert user_params == (10,)

    insert_sql, insert_params = cursor.execute.call_args_list[1].args
    assert "INSERT INTO app_sessions" in insert_sql
    assert insert_params == (
        10,
        "a" * 64,
        "LOCAL",
        expires_at,
        AUDIT_CONTEXT.actor_id,
        AUDIT_CONTEXT.executed_by,
        AUDIT_CONTEXT.session_id,
    )

    connection.transaction.assert_called_once()


@pytest.mark.parametrize(
    "user_row",
    [
        None,
        ("HUMAN", False),
        ("SERVICE", True),
    ],
)
def test_create_session_rejects_invalid_user(repository, user_row):
    repo, _connection, cursor = repository
    cursor.fetchone.return_value = user_row

    with pytest.raises(ValueError, match="Cannot create a session"):
        repo.create_session(
            user_id=10,
            token_hash="a" * 64,
            authentication_method="LOCAL",
            expires_at=datetime.now(UTC)
            + timedelta(days=7),
            audit_context=AUDIT_CONTEXT,
        )

    assert cursor.execute.call_count == 1


def test_get_session_by_token_hash(
    repository,
    session_row,
):
    repo, _connection, cursor = repository
    cursor.fetchone.return_value = (*session_row, True)

    record = repo.get_session_by_token_hash("a" * 64)

    assert isinstance(record, SessionValidationRecord)
    assert record.session.session_id == 1
    assert record.user_is_active is True

    sql, params = cursor.execute.call_args.args
    assert "JOIN app_users" in sql
    assert "s.token_hash = %s" in sql
    assert params == ("a" * 64,)


def test_get_session_by_token_hash_returns_none(repository):
    repo, _connection, cursor = repository
    cursor.fetchone.return_value = None

    assert repo.get_session_by_token_hash("unknown") is None


def test_update_last_activity(repository):
    repo, _connection, cursor = repository
    cursor.rowcount = 1

    result = repo.update_last_activity(1, audit_context=AUDIT_CONTEXT)

    assert result is True

    sql, params = cursor.execute.call_args.args
    assert "UPDATE app_sessions" in sql
    assert "last_activity_at = CURRENT_TIMESTAMP" in sql
    assert "updated_by = %s" in sql
    assert "updated_executed_by = %s" in sql
    assert "updated_session_id = %s" in sql
    assert "revoked_at IS NULL" in sql
    assert params == (
        AUDIT_CONTEXT.actor_id,
        AUDIT_CONTEXT.executed_by,
        AUDIT_CONTEXT.session_id,
        1,
    )


def test_update_last_activity_returns_false(repository):
    repo, _connection, cursor = repository
    cursor.rowcount = 0

    assert repo.update_last_activity(999, audit_context=AUDIT_CONTEXT) is False


def test_revoke_session(repository):
    repo, _connection, cursor = repository
    cursor.rowcount = 1

    result = repo.revoke_session(1, audit_context=AUDIT_CONTEXT)

    assert result is True

    sql, params = cursor.execute.call_args.args
    assert "UPDATE app_sessions" in sql
    assert "revoked_at = CURRENT_TIMESTAMP" in sql
    assert "updated_by = %s" in sql
    assert params == (
        AUDIT_CONTEXT.actor_id,
        AUDIT_CONTEXT.executed_by,
        AUDIT_CONTEXT.session_id,
        1,
    )


def test_revoke_session_returns_false(repository):
    repo, _connection, cursor = repository
    cursor.rowcount = 0

    assert repo.revoke_session(999, audit_context=AUDIT_CONTEXT) is False


def test_revoke_all_user_sessions(repository):
    repo, _connection, cursor = repository
    cursor.rowcount = 3

    result = repo.revoke_all_user_sessions(10, audit_context=AUDIT_CONTEXT)

    assert result == 3

    sql, params = cursor.execute.call_args.args
    assert "UPDATE app_sessions" in sql
    assert "user_id = %s" in sql
    assert params == (
        AUDIT_CONTEXT.actor_id,
        AUDIT_CONTEXT.executed_by,
        AUDIT_CONTEXT.session_id,
        10,
    )


def test_rotate_session(repository, session_row):
    repo, _connection, cursor = repository

    now = datetime.now(UTC)
    original_expiry = now + timedelta(days=3)
    original_creation = now - timedelta(hours=25)
    last_activity = now - timedelta(minutes=5)

    cursor.fetchone.side_effect = [
        (10, "HUMAN", True),
        (
            10,
            "HUMAN",
            "a" * 64,
            "LOCAL",
            original_expiry,
            None,
            original_creation,
            last_activity,
        ),
        (now,),
        session_row,
    ]
    cursor.rowcount = 1

    replacement = repo.rotate_session(
        session_id=1,
        new_token_hash="b" * 64,
        audit_context=AUDIT_CONTEXT,
    )

    assert isinstance(replacement, Session)

    insert_call = cursor.execute.call_args_list[3]
    insert_sql, insert_params = insert_call.args

    assert "INSERT INTO app_sessions" in insert_sql
    assert insert_params == (
        10,
        "HUMAN",
        "b" * 64,
        "LOCAL",
        now,
        original_expiry,
        AUDIT_CONTEXT.actor_id,
        AUDIT_CONTEXT.executed_by,
        AUDIT_CONTEXT.session_id,
    )

    revoke_call = cursor.execute.call_args_list[4]
    revoke_sql, revoke_params = revoke_call.args

    assert "UPDATE app_sessions" in revoke_sql
    assert "updated_by = %s" in revoke_sql
    assert revoke_params == (
        AUDIT_CONTEXT.actor_id,
        AUDIT_CONTEXT.executed_by,
        AUDIT_CONTEXT.session_id,
        1,
    )


def test_rotate_session_rejects_revoked_session(repository):
    repo, _connection, cursor = repository

    now = datetime.now(UTC)

    cursor.fetchone.side_effect = [
        (10, "HUMAN", True),
        (
            10,
            "HUMAN",
            "a" * 64,
            "LOCAL",
            now + timedelta(days=3),
            now - timedelta(minutes=1),
            now - timedelta(hours=25),
            now - timedelta(minutes=5),
        ),
        (now,),
    ]

    assert repo.rotate_session(1, "b" * 64, audit_context=AUDIT_CONTEXT) is None

    assert cursor.execute.call_count == 3


def test_rotate_session_rejects_inactive_user(repository):
    repo, _connection, cursor = repository

    cursor.fetchone.return_value = (10, "HUMAN", False)

    assert repo.rotate_session(1, "b" * 64, audit_context=AUDIT_CONTEXT) is None

    assert cursor.execute.call_count == 1


def test_rotate_session_rejects_session_under_24_hours(
    repository,
):
    repo, _connection, cursor = repository

    now = datetime.now(UTC)

    cursor.fetchone.side_effect = [
        (10, "HUMAN", True),
        (
            10,
            "HUMAN",
            "a" * 64,
            "LOCAL",
            now + timedelta(days=3),
            None,
            now - timedelta(hours=12),
            now - timedelta(minutes=5),
        ),
        (now,),
    ]

    assert repo.rotate_session(1, "b" * 64, audit_context=AUDIT_CONTEXT) is None

    assert cursor.execute.call_count == 3


def test_session_columns_include_expected_fields():
    for field in (
        "session_id",
        "user_id",
        "user_type",
        "token_hash",
        "authentication_method",
        "last_activity_at",
        "expires_at",
        "revoked_at",
        "created_at",
        "created_by",
        "created_executed_by",
        "created_session_id",
        "updated_at",
        "updated_by",
        "updated_executed_by",
        "updated_session_id",
    ):
        assert field in SESSION_COLUMNS


def test_rotate_session_rejects_expired_session(repository):
    repo, _connection, cursor = repository

    now = datetime.now(UTC)

    cursor.fetchone.side_effect = [
        (10, "HUMAN", True),
        (
            10,
            "HUMAN",
            "old-token-hash",
            "PASSWORD",
            now - timedelta(minutes=1),  # Expired
            None,                        # Not revoked
            now - timedelta(hours=25),   # Older than 24 hours
            now - timedelta(minutes=5),  # Recent activity
        ),
        (now,),
    ]

    result = repo.rotate_session(
        session_id=1,
        new_token_hash="new-token-hash",
        audit_context=AUDIT_CONTEXT,
    )

    assert result is None
    assert cursor.execute.call_count == 3


def test_rotate_session_rejects_idle_session(repository):
    repo, _connection, cursor = repository

    now = datetime.now(UTC)

    cursor.fetchone.side_effect = [
        (10, "HUMAN", True),
        (
            10,
            "HUMAN",
            "old-token-hash",
            "PASSWORD",
            now + timedelta(days=6),     # Not expired
            None,                        # Not revoked
            now - timedelta(hours=25),   # Older than 24 hours
            now - timedelta(minutes=31), # Idle for over 30 minutes
        ),
        (now,),
    ]

    result = repo.rotate_session(
        session_id=1,
        new_token_hash="new-token-hash",
        audit_context=AUDIT_CONTEXT,
    )

    assert result is None
    assert cursor.execute.call_count == 3


def test_rotate_session_rejects_missing_user(repository):
    repo, _connection, cursor = repository

    cursor.fetchone.return_value = None

    result = repo.rotate_session(
        session_id=1,
        new_token_hash="new-token-hash",
        audit_context=AUDIT_CONTEXT,
    )

    assert result is None
    assert cursor.execute.call_count == 1


def test_rotate_session_rejects_missing_session(repository):
    repo, _connection, cursor = repository

    cursor.fetchone.side_effect = [
        (10, "HUMAN", True),
        None,
    ]

    result = repo.rotate_session(
        session_id=999,
        new_token_hash="new-token-hash",
        audit_context=AUDIT_CONTEXT,
    )

    assert result is None
    assert cursor.execute.call_count == 2