"""Unit tests for the PostgreSQL application user repository."""

from unittest.mock import MagicMock

import pytest

from backend.app.audit import AuditContext
from backend.app.auth.models import AppUser
from backend.app.auth.user_repository import (
    USER_COLUMNS,
    PostgresUserRepository,
)


@pytest.fixture
def repository():
    connection = MagicMock()
    return PostgresUserRepository(connection), connection


@pytest.fixture
def audit_context():
    return AuditContext(
        actor_id=101,
        executed_by=202,
        session_id=303,
    )


@pytest.fixture
def user_row():
    return (
        1,
        "HUMAN",
        "Test User",
        "test@example.com",
        "+919876543210",
        None,
        True,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )


def test_user_from_row(repository, user_row):
    repo, connection = repository
    connection.cursor.return_value.__enter__.return_value.fetchone.return_value = (
        user_row
    )

    user = repo.get_user_by_id(1)

    assert isinstance(user, AppUser)
    assert user.user_id == 1
    assert user.user_type == "HUMAN"
    assert user.email == "test@example.com"


def test_create_user(repository, user_row, audit_context):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    user_data = {
        "user_type": "HUMAN",
        "display_name": "Test User",
        "email": "test@example.com",
        "phone_number": "+919876543210",
        "password_hash": None,
    }

    user = repo.create_user(
        user_data,
        audit_context=audit_context,
    )

    assert isinstance(user, AppUser)
    assert user.user_id == 1
    cursor.execute.assert_called_once()

    sql, params = cursor.execute.call_args.args
    assert "INSERT INTO app_users" in sql
    assert "created_by" in sql
    assert "created_executed_by" in sql
    assert "created_session_id" in sql
    assert params == (
        *tuple(user_data.values()),
        audit_context.actor_id,
        audit_context.executed_by,
        audit_context.session_id,
    )


def test_create_user_rejects_invalid_fields(repository, audit_context):
    repo, connection = repository

    with pytest.raises(ValueError, match="Invalid user creation fields"):
        repo.create_user(
            {
                "user_type": "HUMAN",
                "unexpected_field": "value",
            },
            audit_context=audit_context,
        )

    connection.cursor.assert_not_called()


def test_create_user_rejects_missing_fields(repository, audit_context):
    repo, connection = repository

    with pytest.raises(ValueError, match="Missing required user creation fields"):
        repo.create_user(
            {
                "user_type": "HUMAN",
                "display_name": "Test User",
            },
            audit_context=audit_context,
        )

    connection.cursor.assert_not_called()


def test_get_user_by_id(repository, user_row):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    user = repo.get_user_by_id(1)

    assert user.user_id == 1
    cursor.execute.assert_called_once()
    assert cursor.execute.call_args.args[1] == (1,)


def test_get_user_by_id_returns_none_when_missing(repository):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    assert repo.get_user_by_id(999) is None


def test_get_user_by_email(repository, user_row):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    user = repo.get_user_by_email("test@example.com")

    assert user.email == "test@example.com"
    cursor.execute.assert_called_once()
    sql, params = cursor.execute.call_args.args
    assert "FROM app_users" in sql
    assert "user_type = 'HUMAN'" in sql
    assert "email = %s" in sql
    assert params == ("test@example.com",)


def test_get_user_by_email_returns_none_when_missing(repository):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    assert repo.get_user_by_email("missing@example.com") is None


def test_list_users(repository, user_row):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [user_row]

    users = repo.list_users(
        search="Test",
        user_type="HUMAN",
        limit=10,
        offset=5,
    )

    assert len(users) == 1
    assert users[0].display_name == "Test User"

    sql, params = cursor.execute.call_args.args
    assert "ILIKE" in sql
    assert "user_type = %s" in sql
    assert params == ("%Test%", "%Test%", "%Test%", "HUMAN", 10, 5)


def test_list_users_without_filters(repository, user_row):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [user_row]

    users = repo.list_users()

    assert len(users) == 1
    sql, params = cursor.execute.call_args.args
    assert "WHERE" not in sql
    assert params == (20, 0)


def test_list_users_returns_empty_list(repository):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []

    assert repo.list_users() == []


def test_update_user_status(repository, user_row, audit_context):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    user = repo.update_user_status(
        1,
        False,
        audit_context=audit_context,
    )

    assert user.user_id == 1
    sql, params = cursor.execute.call_args_list[0].args
    assert "UPDATE app_users" in sql
    assert "is_active = %s" in sql
    assert "updated_by = %s" in sql
    assert "updated_executed_by = %s" in sql
    assert "updated_session_id = %s" in sql
    assert params == (
        False,
        audit_context.actor_id,
        audit_context.executed_by,
        audit_context.session_id,
        1,
    )

    session_sql, session_params = cursor.execute.call_args_list[1].args
    assert "UPDATE app_sessions" in session_sql
    assert "updated_by = %s" in session_sql
    assert "updated_executed_by = %s" in session_sql
    assert "updated_session_id = %s" in session_sql
    assert session_params == (
        audit_context.actor_id,
        audit_context.executed_by,
        audit_context.session_id,
        1,
    )


def test_update_user_status_returns_none_when_missing(
    repository,
    audit_context,
):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    assert (
        repo.update_user_status(
            999,
            False,
            audit_context=audit_context,
        )
        is None
    )
    cursor.execute.assert_called_once()


def test_update_password_hash(repository, user_row, audit_context):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    password_hash = "$argon2id$example"

    user = repo.update_password_hash(
        1,
        password_hash,
        audit_context=audit_context,
    )

    assert user.user_id == 1
    sql, params = cursor.execute.call_args_list[0].args
    assert "user_type = 'HUMAN'" in sql
    assert "updated_by = %s" in sql
    assert "updated_executed_by = %s" in sql
    assert "updated_session_id = %s" in sql
    assert params == (
        password_hash,
        audit_context.actor_id,
        audit_context.executed_by,
        audit_context.session_id,
        1,
    )

    session_sql, session_params = cursor.execute.call_args_list[1].args
    assert "UPDATE app_sessions" in session_sql
    assert "updated_by = %s" in session_sql
    assert "updated_executed_by = %s" in session_sql
    assert "updated_session_id = %s" in session_sql
    assert session_params == (
        audit_context.actor_id,
        audit_context.executed_by,
        audit_context.session_id,
        1,
    )


def test_update_password_hash_returns_none_when_missing(
    repository,
    audit_context,
):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    assert (
        repo.update_password_hash(
            999,
            "$argon2id$example",
            audit_context=audit_context,
        )
        is None
    )
    cursor.execute.assert_called_once()


def test_user_columns_include_all_expected_fields():
    for field in (
        "user_id",
        "user_type",
        "display_name",
        "email",
        "phone_number",
        "password_hash",
        "is_active",
        "created_at",
        "created_by",
        "created_executed_by",
        "created_session_id",
        "updated_at",
        "updated_by",
        "updated_executed_by",
        "updated_session_id",
        "attribute5",
    ):
        assert field in USER_COLUMNS
