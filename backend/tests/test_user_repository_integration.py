
"""Integration tests for the PostgreSQL application user repository."""

from uuid import uuid4

import pytest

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
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_name = 'app_users'
                      AND column_name = 'phone_number'
                )
                """
            )
            migration_applied = cursor.fetchone()[0]

        if not migration_applied:
            pytest.skip(
                "Migration 033 is pending; app_users.phone_number "
                "does not exist."
            )

        try:
            with connection.transaction():
                repository = PostgresUserRepository(connection)
                yield repository

                # Roll back every test write.
                raise RollbackTestTransaction()
        except RollbackTestTransaction:
            pass
    finally:
        connection.close()


def create_test_human(repository, suffix=None):
    suffix = suffix or uuid4().hex[:12]

    return repository.create_user(
        {
            "user_type": "HUMAN",
            "display_name": f"Integration User {suffix}",
            "email": f"user-{suffix}@example.com",
            "phone_number": "+919876543210",
            "password_hash": None,
        }
    )


def test_create_human_user(isolated_repository):
    user = create_test_human(isolated_repository)

    assert user.user_id > 0
    assert user.user_type == "HUMAN"
    assert user.display_name.startswith("Integration User")
    assert user.email.endswith("@example.com")
    assert user.phone_number == "+919876543210"
    assert user.password_hash is None
    assert user.is_active is True
    assert user.created_at is not None
    assert user.updated_at is not None


def test_create_service_user_without_contact_details(
    isolated_repository,
):
    repository = isolated_repository

    user = repository.create_user(
        {
            "user_type": "SERVICE",
            "display_name": "Integration Service",
            "email": None,
            "phone_number": None,
            "password_hash": None,
        }
    )

    assert user.user_id > 0
    assert user.user_type == "SERVICE"
    assert user.email is None
    assert user.phone_number is None
    assert user.password_hash is None


def test_multiple_human_users_can_share_phone_number(
    isolated_repository,
):
    repository = isolated_repository

    first = create_test_human(repository)
    second = create_test_human(repository)

    assert first.user_id != second.user_id
    assert first.phone_number == second.phone_number


def test_get_user_by_id(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)
    retrieved = repository.get_user_by_id(created.user_id)

    assert retrieved == created


def test_get_unknown_user_returns_none(isolated_repository):
    repository = isolated_repository

    assert repository.get_user_by_id(-1) is None


def test_get_user_by_email(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)
    retrieved = repository.get_user_by_email(created.email)

    assert retrieved == created


def test_get_unknown_email_returns_none(isolated_repository):
    repository = isolated_repository

    assert (
        repository.get_user_by_email(
            "unknown-user@example.com"
        )
        is None
    )


def test_list_users(isolated_repository):
    repository = isolated_repository

    first = create_test_human(repository)
    second = create_test_human(repository)

    users = repository.list_users(limit=100)

    user_ids = {user.user_id for user in users}

    assert first.user_id in user_ids
    assert second.user_id in user_ids


def test_list_users_search_by_name(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)

    results = repository.list_users(
        search=created.display_name
    )

    assert any(user.user_id == created.user_id for user in results)


def test_list_users_search_by_email(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)

    results = repository.list_users(
        search=created.email
    )

    assert any(user.user_id == created.user_id for user in results)


def test_list_users_search_by_phone(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)

    results = repository.list_users(
        search=created.phone_number
    )

    assert any(user.user_id == created.user_id for user in results)


def test_list_users_filter_by_user_type(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)

    results = repository.list_users(user_type="HUMAN")

    assert all(user.user_type == "HUMAN" for user in results)
    assert any(user.user_id == created.user_id for user in results)


def test_list_users_pagination(isolated_repository):
    repository = isolated_repository

    first = create_test_human(repository)
    second = create_test_human(repository)
    third = create_test_human(repository)

    users = repository.list_users(limit=2, offset=0)

    user_ids = {user.user_id for user in users}

    assert len(users) == 2
    assert first.user_id not in user_ids
    assert second.user_id in user_ids
    assert third.user_id in user_ids


def test_update_user_status(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)

    updated = repository.update_user_status(
        created.user_id,
        False,
    )

    assert updated is not None
    assert updated.user_id == created.user_id
    assert updated.is_active is False


def test_update_unknown_user_status_returns_none(
    isolated_repository,
):
    repository = isolated_repository

    assert repository.update_user_status(-1, False) is None


def test_update_password_hash(isolated_repository):
    repository = isolated_repository

    created = create_test_human(repository)
    password_hash = "$argon2id$integration-test"

    updated = repository.update_password_hash(
        created.user_id,
        password_hash,
    )

    assert updated is not None
    assert updated.password_hash == password_hash


def test_update_service_password_hash_returns_none(
    isolated_repository,
):
    repository = isolated_repository

    service_user = repository.create_user(
        {
            "user_type": "SERVICE",
            "display_name": "Integration Service",
            "email": None,
            "phone_number": None,
            "password_hash": None,
        }
    )

    result = repository.update_password_hash(
        service_user.user_id,
        "$argon2id$integration-test",
    )

    assert result is None


def test_update_unknown_user_password_returns_none(
    isolated_repository,
):
    repository = isolated_repository

    assert (
        repository.update_password_hash(
            -1,
            "$argon2id$integration-test",
        )
        is None
    )
