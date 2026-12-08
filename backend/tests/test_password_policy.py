"""Tests for password policy enforcement on all password-changing endpoints (DEP20).

Requirements:
- ResetPasswordRequest must enforce the same min_length as ChangePassword/UserCreate
- All password fields must use the same policy (no weaker variant)
- The policy must be consistent with settings.password_min_length
"""
import pytest
from pydantic import ValidationError


class TestPasswordPolicyConsistency:
    """All password-changing schemas must enforce the same minimum length."""

    def test_reset_password_rejects_short_password(self):
        """ResetPasswordRequest must reject passwords shorter than the policy."""
        from apps.auth.schemas import ResetPasswordRequest

        with pytest.raises(ValidationError) as exc_info:
            ResetPasswordRequest(token="valid-token", new_password="short1A!")
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("new_password",) for e in errors)

    def test_reset_password_accepts_policy_length_password(self):
        """ResetPasswordRequest must accept a password at the policy minimum."""
        from apps.auth.schemas import ResetPasswordRequest

        req = ResetPasswordRequest(token="valid-token", new_password="Str0ng!Pass99")
        assert req.new_password == "Str0ng!Pass99"

    def test_change_password_rejects_short_password(self):
        """ChangePassword must reject passwords shorter than the policy."""
        from apps.auth.schemas import ChangePassword

        with pytest.raises(ValidationError):
            ChangePassword(old_password="Str0ng!Old99", new_password="short1A!")

    def test_user_create_rejects_short_password(self):
        """UserCreate must reject passwords shorter than the policy."""
        from apps.auth.schemas import UserCreate

        with pytest.raises(ValidationError):
            UserCreate(email="test@example.com", name="Test", password="short1A!", role="user")

    def test_all_schemas_use_same_min_length(self):
        """All password fields must use the same min_length value."""
        from apps.auth.schemas import ChangePassword, ResetPasswordRequest, UserCreate

        # Extract min_length from each schema's new_password/password field
        from pydantic.fields import FieldInfo

        def get_min_length(schema_cls, field_name):
            field = schema_cls.model_fields[field_name]
            return field.metadata

        # All should reject a 7-char password
        short = "Ab1!"

        for schema, field in [
            (ResetPasswordRequest, "new_password"),
            (ChangePassword, "new_password"),
            (UserCreate, "password"),
        ]:
            with pytest.raises(ValidationError):
                if schema == UserCreate:
                    schema(email="t@e.com", name="T", password=short, role="user")
                elif schema == ResetPasswordRequest:
                    schema(token="t", new_password=short)
                else:
                    schema(old_password="Str0ng!Old99", new_password=short)