
"""Unit tests for application user creation workflow."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from psycopg.errors import UniqueViolation

from backend.app.auth.user_service import (
    DuplicateUserEmailError,
    UserService,
)


class UniqueViolationWithConstraint(UniqueViolation):
    """Test exception with a simulated PostgreSQL constraint diagnostic."""

    def __init__(self, message, constraint_name):
        super().__init__(message)
        self._test_diag = SimpleNamespace(
            constraint_name=constraint_name
        )

    @property
    def diag(self):
        return self._test_diag

@pytest.fixture
def repository():
    return MagicMock()


@pytest.fixture
def service(repository):
    return UserService(repository)


def test_create_human_with_password(service, repository):
    with patch(
        "backend.app.auth.user_service.hash_password",
        return_value="$argon2id$test-hash",
    ) as hash_mock:
        service.create_user(
            user_type="HUMAN",
            display_name="Test User",
            email="TEST@example.com",
            phone_number="9876543210",
            password="SecurePassword123!",
        )

    hash_mock.assert_called_once_with("SecurePassword123!")

    user_data = repository.create_user.call_args.args[0]

    assert user_data == {
        "user_type": "HUMAN",
        "display_name": "Test User",
        "email": "test@example.com",
        "phone_number": "+919876543210",
        "password_hash": "$argon2id$test-hash",
    }


def test_create_human_without_password(service, repository):
    with patch(
        "backend.app.auth.user_service.hash_password"
    ) as hash_mock:
        service.create_user(
            user_type="HUMAN",
            display_name="SSO User",
            email="sso@example.com",
            phone_number="9876543210",
        )

    hash_mock.assert_not_called()

    user_data = repository.create_user.call_args.args[0]
    assert user_data["password_hash"] is None


def test_create_service_without_password(service, repository):
    service.create_user(
        user_type="SERVICE",
        display_name="System Account",
    )

    user_data = repository.create_user.call_args.args[0]

    assert user_data == {
        "user_type": "SERVICE",
        "display_name": "System Account",
        "email": None,
        "phone_number": None,
        "password_hash": None,
    }


def test_service_user_password_is_rejected(service, repository):
    with pytest.raises(
        ValueError,
        match="SERVICE users cannot have passwords",
    ):
        service.create_user(
            user_type="SERVICE",
            display_name="System Account",
            password="SomePassword123!",
        )

    repository.create_user.assert_not_called()


def test_plaintext_password_never_reaches_repository(
    service,
    repository,
):
    plaintext_password = "SecurePassword123!"

    with patch(
        "backend.app.auth.user_service.hash_password",
        return_value="$argon2id$hashed-value",
    ):
        service.create_user(
            user_type="HUMAN",
            display_name="Test User",
            email="test@example.com",
            phone_number="9876543210",
            password=plaintext_password,
        )

    user_data = repository.create_user.call_args.args[0]

    assert plaintext_password not in user_data.values()
    assert user_data["password_hash"] == "$argon2id$hashed-value"


def test_duplicate_human_email_is_translated(
    service,
    repository,
):
    error = UniqueViolationWithConstraint(
        "Duplicate email",
        "uq_app_users_human_email",
    )

    repository.create_user.side_effect = error

    with pytest.raises(
        DuplicateUserEmailError,
        match="already exists",
    ):
        service.create_user(
            user_type="HUMAN",
            display_name="Test User",
            email="test@example.com",
            phone_number="9876543210",
        )


def test_other_unique_violation_is_not_translated(
    service,
    repository,
):
    error = UniqueViolationWithConstraint(
        "Another uniqueness error",
        "some_other_constraint",
    )

    repository.create_user.side_effect = error

    with pytest.raises(UniqueViolation):
        service.create_user(
            user_type="HUMAN",
            display_name="Test User",
            email="test@example.com",
            phone_number="9876543210",
        )


def test_invalid_human_data_does_not_reach_repository(
    service,
    repository,
):
    with pytest.raises(ValueError, match="Email is mandatory"):
        service.create_user(
            user_type="HUMAN",
            display_name="Test User",
            phone_number="9876543210",
        )

    repository.create_user.assert_not_called()
