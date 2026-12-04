"""Pydantic schemas for the email service."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class EmailMessage(BaseModel):
    """Incoming email request."""

    to: str = Field(..., description="Recipient email address")
    subject: str = Field(..., description="Email subject line")
    template: str = Field(..., description="Template file name (without .html)")
    context: dict[str, Any] = Field(default_factory=dict, description="Template variables")

    @field_validator("subject")
    @classmethod
    def sanitize_subject(cls, v: str) -> str:
        """Sanitize subject to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("template")
    @classmethod
    def sanitize_template(cls, v: str) -> str:
        """Sanitize template name to prevent XSS."""
        return sanitize_plain_text(v)


class EmailResult(BaseModel):
    """Result of an email send operation."""

    sent: bool = Field(..., description="Whether the email was delivered successfully")
    to: str = Field(..., description="Recipient address")
    subject: str = Field(..., description="Subject line that was sent")

    @field_validator("subject")
    @classmethod
    def sanitize_subject(cls, v: str) -> str:
        """Sanitize subject to prevent XSS."""
        return sanitize_plain_text(v)
