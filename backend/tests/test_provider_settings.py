"""Tests for provider configuration endpoints (Phase 0 F4)."""
import pytest
import pytest_asyncio
from httpx import AsyncClient

# ---------------------------------------------------------------------------
# List providers (GET /settings/providers)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_providers(admin_client: AsyncClient) -> None:
    """Admin can list all provider definitions."""
    resp = await admin_client.get("/api/v1/admin/settings/providers")
    assert resp.status_code == 200
    data = resp.json()
    assert "providers" in data
    assert "categories" in data
    assert len(data["providers"]) > 0
    # Verify at least one email provider exists
    email_keys = [p["key"] for p in data["providers"] if p["category"] == "email"]
    assert len(email_keys) > 0
    assert "smtp_sendmail" in email_keys


@pytest.mark.asyncio
async def test_list_providers_by_category(admin_client: AsyncClient) -> None:
    """Admin can filter providers by category."""
    resp = await admin_client.get("/api/v1/admin/settings/providers?category=email")
    assert resp.status_code == 200
    data = resp.json()
    for p in data["providers"]:
        assert p["category"] == "email"


# ---------------------------------------------------------------------------
# Get provider config (GET /settings/providers/{key}/config)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_provider_config_empty(admin_client: AsyncClient) -> None:
    """Get config for a provider with no saved fields returns empty config."""
    resp = await admin_client.get("/api/v1/admin/settings/providers/smtp_sendmail/config")
    assert resp.status_code == 200
    data = resp.json()
    assert data["provider_key"] == "smtp_sendmail"
    assert data["provider_name"] == "SMTP (SendMail)"
    assert data["active"] is False
    assert isinstance(data["fields"], dict)


@pytest.mark.asyncio
async def test_get_unknown_provider_config(admin_client: AsyncClient) -> None:
    """Get config for a non-existent provider returns 404."""
    resp = await admin_client.get("/api/v1/admin/settings/providers/nonexistent/config")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Save provider config (PUT /settings/providers/{key}/config)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_save_provider_config(admin_client: AsyncClient) -> None:
    """Admin can save SMTP provider configuration."""
    fields = {
        "host": "smtp.example.com",
        "port": "587",
        "username": "test@example.com",
        "password": "testpassword123",
        "use_tls": "true",
        "use_ssl": "false",
        "from_email": "sender@example.com",
    }
    resp = await admin_client.put(
        "/api/v1/admin/settings/providers/smtp_sendmail/config",
        json={"fields": fields},
    )
    assert resp.status_code == 200, f"Got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["provider_key"] == "smtp_sendmail"
    assert data["active"] is True  # Saving config activates the provider

    # Verify fields were saved (masked fields return masked values)
    from apps.settings.providers import get_provider
    provider = get_provider("smtp_sendmail")
    masked_fields = {f.name for f in provider["fields"] if f.masked}
    for field_name, expected_value in fields.items():
        if field_name in masked_fields:
            # Masked fields return masked version (stars + last 4 chars)
            if len(expected_value) > 4:
                expected_masked = "*" * (len(expected_value) - 4) + expected_value[-4:]
            else:
                expected_masked = "*" * len(expected_value)
            assert data["fields"][field_name] == expected_masked, f"Field {field_name}: expected {expected_masked}, got {data['fields'][field_name]}"
        else:
            assert data["fields"][field_name] == expected_value


@pytest.mark.asyncio
async def test_save_provider_config_persists(admin_client: AsyncClient) -> None:
    """Saved provider config persists across requests."""
    fields = {
        "host": "smtp.persist.com",
        "port": "465",
        "username": "persist@example.com",
        "password": "persistpass123",
        "use_tls": "false",
        "use_ssl": "true",
        "from_email": "sender@persist.com",
    }
    await admin_client.put(
        "/api/v1/admin/settings/providers/smtp_sendmail/config",
        json={"fields": fields},
    )

    # Get config again and verify
    resp = await admin_client.get("/api/v1/admin/settings/providers/smtp_sendmail/config")
    assert resp.status_code == 200
    data = resp.json()
    # Check unmasked fields directly
    assert data["fields"]["host"] == "smtp.persist.com"
    assert data["fields"]["port"] == "465"
    # Check masked field is masked (persistpass123 -> **********s123)
    assert data["fields"]["password"].endswith("s123")
    assert data["fields"]["password"].startswith("*")


@pytest.mark.asyncio
async def test_save_provider_config_unknown_provider(admin_client: AsyncClient) -> None:
    """Saving config for unknown provider returns 404."""
    resp = await admin_client.put(
        "/api/v1/admin/settings/providers/fake_provider/config",
        json={"fields": {"key": "value"}},
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Toggle provider active (PATCH /settings/providers/{key}/toggle)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_toggle_provider_active(admin_client: AsyncClient) -> None:
    """Admin can toggle provider active status."""
    # First save some config to activate it
    await admin_client.put(
        "/api/v1/admin/settings/providers/smtp_sendmail/config",
        json={"fields": {"host": "smtp.example.com", "from_email": "test@example.com"}},
    )

    # Toggle off
    resp = await admin_client.patch(
        "/api/v1/admin/settings/providers/smtp_sendmail/active",
        json={"active": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["provider_key"] == "smtp_sendmail"
    assert data["active"] is False

    # Toggle on
    resp = await admin_client.patch(
        "/api/v1/admin/settings/providers/smtp_sendmail/active",
        json={"active": True},
    )
    assert resp.status_code == 200
    assert resp.json()["active"] is True


# ---------------------------------------------------------------------------
# Test provider config (POST /settings/providers/{key}/test)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_test_provider_config(admin_client: AsyncClient) -> None:
    """Admin can test provider configuration."""
    # Save a config first
    await admin_client.put(
        "/api/v1/admin/settings/providers/smtp_sendmail/config",
        json={"fields": {"host": "smtp.example.com", "port": "587"}},
    )

    # Test the config
    resp = await admin_client.post("/api/v1/admin/settings/providers/smtp_sendmail/test")
    assert resp.status_code == 200
    data = resp.json()
    assert "ok" in data
    assert "message" in data


# ---------------------------------------------------------------------------
# Auth requirements
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_providers_unauthenticated(client: AsyncClient) -> None:
    """Unauthenticated access returns 401."""
    resp = await client.get("/api/v1/admin/settings/providers")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_save_provider_config_unauthenticated(client: AsyncClient) -> None:
    """Unauthenticated save returns 401."""
    resp = await client.put(
        "/api/v1/admin/settings/providers/smtp_sendmail/config",
        json={"fields": {"host": "smtp.example.com"}},
    )
    assert resp.status_code == 401
