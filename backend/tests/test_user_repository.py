
"""Unit tests for the PostgreSQL application user repository."""

from unittest.mock import MagicMock

import pytest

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


def test_create_user(repository, user_row):
    repo, connection = repository
    connection.cursor.return_value.__enter__.return_value.fetchone.return_value = (
        user_row
    )

    user_data = {
        "user_type": "HUMAN",
        "display_name": "Test User",
        "email": "test@example.com",
        "phone_number": "+919876543210",
        "password_hash": None,
    }

    user = repo.create_user(user_data)

    assert isinstance(user, AppUser)
    assert user.user_id == 1
    connection.cursor.return_value.__enter__.return_value.execute.assert_called_once()

    sql, params = (
        connection.cursor.return_value.__enter__.return_value.execute.call_args.args
    )
    assert "INSERT INTO app_users" in sql
    assert params == tuple(user_data.values())


def test_create_user_rejects_invalid_fields(repository):
    repo, connection = repository

    with pytest.raises(ValueError, match="Invalid user creation fields"):
        repo.create_user(
            {
                "user_type": "HUMAN",
                "unexpected_field": "value",
            }
        )

    connection.cursor.assert_not_called()


def test_create_user_rejects_missing_fields(repository):
    repo, connection = repository

    with pytest.raises(ValueError, match="Missing required user creation fields"):
        repo.create_user(
            {
                "user_type": "HUMAN",
                "display_name": "Test User",
            }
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

    session_sql, session_params = cursor.execute.call_args_list[1].args

    assert "UPDATE app_sessions" in session_sql
    assert session_params == (1,)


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


def test_update_user_status(repository, user_row):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    user = repo.update_user_status(1, False)

    assert user.user_id == 1
    sql, params = cursor.execute.call_args_list[0].args
    assert "UPDATE app_users" in sql
    assert "is_active = %s" in sql
    assert params == (False, 1)

    session_sql, session_params = cursor.execute.call_args_list[1].args

    assert "UPDATE app_sessions" in session_sql
    assert session_params == (1,)


def test_update_user_status_returns_none_when_missing(repository):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    assert repo.update_user_status(999, False) is None


def test_update_password_hash(repository, user_row):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = user_row

    password_hash = "$argon2id$example"

    user = repo.update_password_hash(1, password_hash)

    assert user.user_id == 1
    sql, params = cursor.execute.call_args_list[0].args
    assert "user_type = 'HUMAN'" in sql
    assert params == (password_hash, 1)

    session_sql, session_params = cursor.execute.call_args_list[1].args

    assert "UPDATE app_sessions" in session_sql
    assert session_params == (1,)


def test_update_password_hash_returns_none_when_missing(repository):
    repo, connection = repository
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    assert repo.update_password_hash(999, "$argon2id$example") is None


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
        "updated_at",
        "attribute5",
    ):
        assert field in USER_COLUMNS
