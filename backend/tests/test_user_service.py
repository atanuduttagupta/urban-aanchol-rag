
"""Unit tests for application user validation and normalization."""

import pytest

from backend.app.auth.user_service import UserService


@pytest.mark.parametrize(
    ("input_value", "expected"),
    [
        ("HUMAN", "HUMAN"),
        ("human", "HUMAN"),
        (" SERVICE ", "SERVICE"),
    ],
)
def test_validate_user_type(input_value, expected):
    assert UserService.validate_user_type(input_value) == expected


@pytest.mark.parametrize(
    "input_value",
    ["", "ADMIN", "CUSTOMER", None, 123],
)
def test_validate_user_type_rejects_invalid_values(input_value):
    with pytest.raises(ValueError):
        UserService.validate_user_type(input_value)


def test_normalize_display_name():
    assert UserService.normalize_display_name("  Atanu  ") == "Atanu"


@pytest.mark.parametrize(
    "input_value",
    ["", "   ", None, 123],
)
def test_normalize_display_name_rejects_invalid_values(input_value):
    with pytest.raises(ValueError):
        UserService.normalize_display_name(input_value)


def test_normalize_display_name_rejects_name_over_150_characters():
    with pytest.raises(ValueError):
        UserService.normalize_display_name("A" * 151)


def test_normalize_email():
    assert (
        UserService.normalize_email("  USER@Example.COM  ")
        == "user@example.com"
    )


def test_normalize_email_accepts_none():
    assert UserService.normalize_email(None) is None


def test_normalize_email_converts_blank_to_none():
    assert UserService.normalize_email("   ") is None


@pytest.mark.parametrize(
    "input_value",
    [
        "invalid-email",
        "user@",
        "@example.com",
        "user name@example.com",
    ],
)
def test_normalize_email_rejects_invalid_values(input_value):
    with pytest.raises(ValueError):
        UserService.normalize_email(input_value)


def test_normalize_email_rejects_email_over_254_characters():
    with pytest.raises(ValueError):
        UserService.normalize_email("a" * 245 + "@example.com")


def test_normalize_phone_number_indian_number():
    assert (
        UserService.normalize_phone_number("9876543210")
        == "+919876543210"
    )


def test_normalize_phone_number_indian_number_with_country_code():
    assert (
        UserService.normalize_phone_number("+91 98765 43210")
        == "+919876543210"
    )


def test_normalize_phone_number_international_number():
    assert (
        UserService.normalize_phone_number("+1 650-253-0000")
        == "+16502530000"
    )


def test_normalize_phone_number_accepts_none():
    assert UserService.normalize_phone_number(None) is None


def test_normalize_phone_number_converts_blank_to_none():
    assert UserService.normalize_phone_number("   ") is None


@pytest.mark.parametrize(
    "input_value",
    ["123", "abcdefghij", "+999123456789", 9876543210],
)
def test_normalize_phone_number_rejects_invalid_values(input_value):
    with pytest.raises(ValueError):
        UserService.normalize_phone_number(input_value)


def test_normalize_user_data_for_human():
    result = UserService.normalize_user_data(
        user_type="human",
        display_name="  Atanu Dutta  ",
        email=" ATANU@EXAMPLE.COM ",
        phone_number="9876543210",
    )

    assert result == {
        "user_type": "HUMAN",
        "display_name": "Atanu Dutta",
        "email": "atanu@example.com",
        "phone_number": "+919876543210",
    }


def test_normalize_user_data_for_service_without_contact_details():
    result = UserService.normalize_user_data(
        user_type="SERVICE",
        display_name="  System Account ",
        email=None,
        phone_number=None,
    )

    assert result == {
        "user_type": "SERVICE",
        "display_name": "System Account",
        "email": None,
        "phone_number": None,
    }


def test_normalize_user_data_for_service_with_contact_details():
    result = UserService.normalize_user_data(
        user_type="SERVICE",
        display_name="Service Account",
        email=" SERVICE@EXAMPLE.COM ",
        phone_number="9876543210",
    )

    assert result["email"] == "service@example.com"
    assert result["phone_number"] == "+919876543210"


@pytest.mark.parametrize(
    ("email", "phone_number", "expected_message"),
    [
        (None, "9876543210", "Email is mandatory"),
        ("user@example.com", None, "Phone number is mandatory"),
        (None, None, "Email is mandatory"),
    ],
)
def test_normalize_user_data_rejects_human_without_required_contacts(
    email,
    phone_number,
    expected_message,
):
    with pytest.raises(ValueError, match=expected_message):
        UserService.normalize_user_data(
            user_type="HUMAN",
            display_name="Test User",
            email=email,
            phone_number=phone_number,
        )
