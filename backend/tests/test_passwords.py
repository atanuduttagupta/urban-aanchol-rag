
import pytest

from backend.app.auth.passwords import hash_password, verify_password


def test_hash_password_returns_argon2id_hash():
    password_hash = hash_password("Test-Password-123")

    assert password_hash.startswith("$argon2id$")


def test_hash_password_generates_unique_salts():
    first_hash = hash_password("Test-Password-123")
    second_hash = hash_password("Test-Password-123")

    assert first_hash != second_hash


def test_verify_password_accepts_correct_password():
    password_hash = hash_password("Test-Password-123")

    assert verify_password("Test-Password-123", password_hash) is True


def test_verify_password_rejects_incorrect_password():
    password_hash = hash_password("Test-Password-123")

    assert verify_password("Wrong-Password", password_hash) is False


def test_verify_password_rejects_malformed_hash():
    assert verify_password("Test-Password-123", "not-a-valid-hash") is False


@pytest.mark.parametrize("password", ["", None, 123])
def test_hash_password_rejects_invalid_password(password):
    with pytest.raises(ValueError):
        hash_password(password)


def test_verify_password_rejects_invalid_input_types():
    assert verify_password(None, "some-hash") is False
    assert verify_password("password", None) is False
