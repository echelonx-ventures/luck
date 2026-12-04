"""Pydantic schemas for provider configuration."""

from typing import Any

from pydantic import BaseModel, Field


class ProviderFieldSchema(BaseModel):
    """A single field definition for a provider."""

    name: str
    label: str
    field_type: str = "text"
    required: bool = True
    default: Any = ""
    help_text: str = ""
    choices: list[str] = []
    masked: bool = False


class ProviderDefinition(BaseModel):
    """Full provider definition returned to the UI."""

    key: str
    name: str
    category: str
    icon: str = ""
    description: str = ""
    fields: list[ProviderFieldSchema]


class ProviderListResponse(BaseModel):
    """List of all available providers."""

    providers: list[ProviderDefinition]
    categories: list[str]


class ProviderConfigRequest(BaseModel):
    """Submit provider field values."""

    fields: dict[str, str] = Field(..., description="field_name -> value")


class ProviderConfigResponse(BaseModel):
    """Saved provider config (secrets are masked)."""

    provider_key: str
    provider_name: str
    active: bool
    fields: dict[str, str]


class ProviderActiveRequest(BaseModel):
    """Set a provider as active for its category."""

    active: bool = True
