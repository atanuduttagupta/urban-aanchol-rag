"""Application user validation, normalization, and creation."""

import re

import phonenumbers
from phonenumbers import NumberParseException
from psycopg.errors import UniqueViolation

from backend.app.audit.models import AuditContext
from backend.app.auth.passwords import hash_password
from backend.app.auth.user_repository import PostgresUserRepository


class DuplicateUserEmailError(ValueError):
    """Raised when a HUMAN email address is already registered."""


class UserService:
    """Validate and manage application users."""

    EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def __init__(self, repository: PostgresUserRepository) -> None:
        self.repository = repository

    @staticmethod
    def validate_user_type(user_type: str) -> str:
        if not isinstance(user_type, str):
            raise ValueError("User type must be HUMAN or SERVICE.")

        normalized = user_type.strip().upper()

        if normalized not in {"HUMAN", "SERVICE"}:
            raise ValueError("User type must be HUMAN or SERVICE.")

        return normalized

    @staticmethod
    def normalize_display_name(display_name: str) -> str:
        if not isinstance(display_name, str):
            raise ValueError("Display name is required.")

        normalized = display_name.strip()

        if not normalized:
            raise ValueError("Display name is required.")

        if len(normalized) > 150:
            raise ValueError("Display name cannot exceed 150 characters.")

        return normalized

    @classmethod
    def normalize_email(cls, email: str | None) -> str | None:
        if email is None:
            return None

        if not isinstance(email, str):
            raise ValueError("Email must be a string.")

        normalized = email.strip().lower()

        if not normalized:
            return None

        if len(normalized) > 254:
            raise ValueError("Email cannot exceed 254 characters.")

        if not cls.EMAIL_PATTERN.fullmatch(normalized):
            raise ValueError("Invalid email address.")

        return normalized

    @staticmethod
    def normalize_phone_number(
        phone_number: str | None,
    ) -> str | None:
        if phone_number is None:
            return None

        if not isinstance(phone_number, str):
            raise ValueError("Phone number must be a string.")

        normalized = phone_number.strip()

        if not normalized:
            return None

        try:
            if normalized.startswith("+"):
                parsed = phonenumbers.parse(normalized, None)
            else:
                parsed = phonenumbers.parse(normalized, "IN")

        except NumberParseException as exc:
            raise ValueError("Invalid phone number.") from exc

        if not phonenumbers.is_valid_number(parsed):
            raise ValueError("Invalid phone number.")

        e164_number = phonenumbers.format_number(
            parsed,
            phonenumbers.PhoneNumberFormat.E164,
        )

        if len(e164_number) > 20:
            raise ValueError("Phone number cannot exceed 20 characters.")

        return e164_number

    @classmethod
    def normalize_user_data(
        cls,
        *,
        user_type: str,
        display_name: str,
        email: str | None,
        phone_number: str | None,
    ) -> dict:
        normalized_type = cls.validate_user_type(user_type)
        normalized_name = cls.normalize_display_name(display_name)
        normalized_email = cls.normalize_email(email)
        normalized_phone = cls.normalize_phone_number(phone_number)

        if normalized_type == "HUMAN":
            if normalized_email is None:
                raise ValueError("Email is mandatory for HUMAN users.")

            if normalized_phone is None:
                raise ValueError("Phone number is mandatory for HUMAN users.")

        return {
            "user_type": normalized_type,
            "display_name": normalized_name,
            "email": normalized_email,
            "phone_number": normalized_phone,
        }

    def create_user(
        self,
        *,
        audit_context: AuditContext,
        user_type: str,
        display_name: str,
        email: str | None = None,
        phone_number: str | None = None,
        password: str | None = None,
    ):
        """Validate and create a HUMAN or SERVICE user."""
        if not isinstance(audit_context, AuditContext):
            raise ValueError("A valid audit context is required.")

        normalized_data = self.normalize_user_data(
            user_type=user_type,
            display_name=display_name,
            email=email,
            phone_number=phone_number,
        )

        normalized_type = normalized_data["user_type"]

        if normalized_type == "SERVICE" and password is not None:
            raise ValueError("SERVICE users cannot have passwords.")

        password_hash = None

        if normalized_type == "HUMAN" and password is not None:
            password_hash = hash_password(password)

        user_data = {
            **normalized_data,
            "password_hash": password_hash,
        }

        try:
            return self.repository.create_user(
                user_data,
                audit_context=audit_context,
            )

        except UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_app_users_human_email":
                raise DuplicateUserEmailError(
                    "A HUMAN user with this email already exists."
                ) from exc

            raise

    def get_user_by_id(self, user_id: int):
        """Retrieve an application user by ID."""
        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("User ID must be a positive integer.")

        if user_id <= 0:
            raise ValueError("User ID must be a positive integer.")

        return self.repository.get_user_by_id(user_id)

    def get_user_by_email(self, email: str):
        """Retrieve a HUMAN user by normalized email."""
        normalized_email = self.normalize_email(email)

        if normalized_email is None:
            raise ValueError("Email is required.")

        return self.repository.get_user_by_email(normalized_email)

    def list_users(
        self,
        search: str | None = None,
        user_type: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ):
        """Search and paginate application users."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("Limit must be a positive integer.")

        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("Offset must be a non-negative integer.")

        if search is not None and not isinstance(search, str):
            raise ValueError("Search must be a string.")

        normalized_search = search.strip() if search else None

        normalized_type = (
            self.validate_user_type(user_type)
            if user_type is not None
            else None
        )

        return self.repository.list_users(
            search=normalized_search or None,
            user_type=normalized_type,
            limit=limit,
            offset=offset,
        )

    def update_user_status(
        self,
        user_id: int,
        is_active: bool,
        *,
        audit_context: AuditContext,
    ):
        """Activate or deactivate an application user."""
        if not isinstance(audit_context, AuditContext):
            raise ValueError("A valid audit context is required.")

        if isinstance(is_active, bool) is False:
            raise ValueError("Account status must be a boolean.")

        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("User ID must be a positive integer.")

        if user_id <= 0:
            raise ValueError("User ID must be a positive integer.")

        return self.repository.update_user_status(
            user_id,
            is_active,
            audit_context=audit_context,
        )

    def update_password(
        self,
        user_id: int,
        password: str,
        *,
        audit_context: AuditContext,
    ):
        """Hash and update a HUMAN user's password."""
        if not isinstance(audit_context, AuditContext):
            raise ValueError("A valid audit context is required.")

        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("User ID must be a positive integer.")

        if user_id <= 0:
            raise ValueError("User ID must be a positive integer.")

        if not isinstance(password, str) or not password:
            raise ValueError("Password must be a non-empty string.")

        password_hash = hash_password(password)

        return self.repository.update_password_hash(
            user_id,
            password_hash,
            audit_context=audit_context,
        )
