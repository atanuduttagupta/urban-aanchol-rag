"""Unit tests for application user service operations."""

from unittest.mock import MagicMock, patch

import pytest

from backend.app.audit import AuditContext
from backend.app.auth.user_service import UserService


@pytest.fixture
def repository():
    return MagicMock()


@pytest.fixture
def service(repository):
    return UserService(repository)


@pytest.fixture
def audit_context():
    return AuditContext(
        actor_id=101,
        executed_by=202,
        session_id=303,
    )


def test_get_user_by_id(service, repository):
    service.get_user_by_id(10)
    repository.get_user_by_id.assert_called_once_with(10)


@pytest.mark.parametrize("user_id", [0, -1, None, "10", True])
def test_get_user_by_id_rejects_invalid_id(service, repository, user_id):
    with pytest.raises(ValueError):
        service.get_user_by_id(user_id)

    repository.get_user_by_id.assert_not_called()


def test_get_user_by_email_normalizes_email(service, repository):
    service.get_user_by_email(" TEST@EXAMPLE.COM ")

    repository.get_user_by_email.assert_called_once_with(
        "test@example.com"
    )


def test_get_user_by_email_rejects_blank_email(service, repository):
    with pytest.raises(ValueError, match="Email is required"):
        service.get_user_by_email("   ")

    repository.get_user_by_email.assert_not_called()


def test_list_users_with_filters(service, repository):
    service.list_users(
        search="  Atanu  ",
        user_type="human",
        limit=10,
        offset=5,
    )

    repository.list_users.assert_called_once_with(
        search="Atanu",
        user_type="HUMAN",
        limit=10,
        offset=5,
    )


def test_list_users_without_filters(service, repository):
    service.list_users()

    repository.list_users.assert_called_once_with(
        search=None,
        user_type=None,
        limit=20,
        offset=0,
    )


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"limit": 0}, "Limit"),
        ({"limit": -1}, "Limit"),
        ({"limit": True}, "Limit"),
        ({"offset": -1}, "Offset"),
        ({"offset": True}, "Offset"),
        ({"search": 123}, "Search"),
        ({"user_type": "INVALID"}, "User type"),
    ],
)
def test_list_users_rejects_invalid_arguments(
    service,
    repository,
    kwargs,
    message,
):
    with pytest.raises(ValueError, match=message):
        service.list_users(**kwargs)

    repository.list_users.assert_not_called()


def test_update_user_status(service, repository, audit_context):
    service.update_user_status(
        10,
        False,
        audit_context=audit_context,
    )

    repository.update_user_status.assert_called_once_with(
        10,
        False,
        audit_context=audit_context,
    )


@pytest.mark.parametrize("user_id", [0, -1, None, "10", True])
def test_update_user_status_rejects_invalid_id(
    service,
    repository,
    audit_context,
    user_id,
):
    with pytest.raises(ValueError, match="User ID"):
        service.update_user_status(
            user_id,
            False,
            audit_context=audit_context,
        )

    repository.update_user_status.assert_not_called()


@pytest.mark.parametrize("is_active", ["false", 0, 1, None])
def test_update_user_status_rejects_non_boolean_status(
    service,
    repository,
    audit_context,
    is_active,
):
    with pytest.raises(ValueError, match="boolean"):
        service.update_user_status(
            10,
            is_active,
            audit_context=audit_context,
        )

    repository.update_user_status.assert_not_called()


def test_update_password_hashes_password(
    service,
    repository,
    audit_context,
):
    with patch(
        "backend.app.auth.user_service.hash_password",
        return_value="$argon2id$test-hash",
    ) as hash_mock:
        service.update_password(
            10,
            "NewPassword123!",
            audit_context=audit_context,
        )

    hash_mock.assert_called_once_with("NewPassword123!")
    repository.update_password_hash.assert_called_once_with(
        10,
        "$argon2id$test-hash",
        audit_context=audit_context,
    )


def test_update_password_rejects_invalid_user_id(
    service,
    repository,
    audit_context,
):
    with pytest.raises(ValueError, match="User ID"):
        service.update_password(
            0,
            "NewPassword123!",
            audit_context=audit_context,
        )

    repository.update_password_hash.assert_not_called()


def test_update_password_rejects_empty_password(
    service,
    repository,
    audit_context,
):
    with pytest.raises(ValueError, match="non-empty"):
        service.update_password(
            10,
            "",
            audit_context=audit_context,
        )

    repository.update_password_hash.assert_not_called()


def test_update_password_never_sends_plaintext_to_repository(
    service,
    repository,
    audit_context,
):
    plaintext = "NewPassword123!"

    with patch(
        "backend.app.auth.user_service.hash_password",
        return_value="$argon2id$hashed-value",
    ):
        service.update_password(
            10,
            plaintext,
            audit_context=audit_context,
        )

    repository_password = (
        repository.update_password_hash.call_args.args[1]
    )

    assert repository_password != plaintext
    assert repository_password == "$argon2id$hashed-value"
    assert (
        repository.update_password_hash.call_args.kwargs["audit_context"]
        is audit_context
    )
