"""Tests for consent management (S17)."""

from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.models import User
from apps.settings.models import UserConsent, ConsentType, ConsentStatus
from apps.settings.service import settings_service
from core.database import async_session
from tests.conftest import session


@pytest.fixture
async def db(session: AsyncSession):
    """Provide a database session using test fixture."""
    yield session


@pytest.fixture
async def test_user(db: AsyncSession):
    """Create a test user."""
    user = User(
        email="consent_test@example.com",
        name="Consent Test User",
        hashed_password="$argon2id$v=19$m=65536,t=3,p=2$test",
        role="user",
        is_active=True,
        tenant_id=1,
    )
    db.add(user)
    await db.flush()
    return user


class TestConsentModel:
    """Test consent model creation and fields."""

    async def test_create_consent_record(self, db: AsyncSession, test_user: User):
        """Test creating a user consent record."""
        consent = UserConsent(
            user_id=test_user.id,
            tenant_id=test_user.tenant_id,
            consent_type=ConsentType.analytics,
            status=ConsentStatus.granted,
            version="1.0",
            ip_address="127.0.0.1",
            user_agent="test-agent",
        )
        db.add(consent)
        await db.flush()

        assert consent.id is not None
        assert consent.user_id == test_user.id
        assert consent.consent_type == ConsentType.analytics
        assert consent.status == ConsentStatus.granted
        assert consent.version == "1.0"
        assert consent.ip_address == "127.0.0.1"
        assert consent.user_agent == "test-agent"

    async def test_consent_types_enum(self):
        """Test consent type enum values."""
        assert ConsentType.necessary.value == "necessary"
        assert ConsentType.analytics.value == "analytics"
        assert ConsentType.marketing.value == "marketing"
        assert ConsentType.personalization.value == "personalization"
        assert ConsentType.third_party.value == "third_party"

    async def test_consent_status_enum(self):
        """Test consent status enum values."""
        assert ConsentStatus.granted.value == "granted"
        assert ConsentStatus.denied.value == "denied"
        assert ConsentStatus.withdrawn.value == "withdrawn"


class TestConsentService:
    """Test consent service methods."""

    async def test_upsert_consent_create(self, db: AsyncSession, test_user: User):
        """Test creating a new consent record via service."""
        consent = await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.analytics,
            status=ConsentStatus.granted,
            version="1.0",
            tenant_id=test_user.tenant_id,
            ip_address="127.0.0.1",
            user_agent="test-agent",
        )

        assert consent.id is not None
        assert consent.user_id == test_user.id
        assert consent.consent_type == ConsentType.analytics
        assert consent.status == ConsentStatus.granted

    async def test_upsert_consent_update(self, db: AsyncSession, test_user: User):
        """Test updating an existing consent record."""
        # Create initial consent
        await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.analytics,
            status=ConsentStatus.granted,
            version="1.0",
            tenant_id=test_user.tenant_id,
        )

        # Update to denied
        consent = await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.analytics,
            status=ConsentStatus.denied,
            version="1.1",
            tenant_id=test_user.tenant_id,
        )

        assert consent.status == ConsentStatus.denied
        assert consent.version == "1.1"

    async def test_get_user_consents(self, db: AsyncSession, test_user: User):
        """Test getting all consents for a user."""
        # Create multiple consents
        for ctype in [ConsentType.necessary, ConsentType.analytics, ConsentType.marketing]:
            await settings_service.upsert_consent(
                db,
                user_id=test_user.id,
                consent_type=ctype,
                status=ConsentStatus.granted,
                version="1.0",
                tenant_id=test_user.tenant_id,
            )

        consents = await settings_service.get_user_consents(db, test_user.id)
        assert len(consents) == 3

        # Check all types present
        types = {c.consent_type for c in consents}
        assert ConsentType.necessary in types
        assert ConsentType.analytics in types
        assert ConsentType.marketing in types

    async def test_get_user_consent_specific(self, db: AsyncSession, test_user: User):
        """Test getting a specific consent for a user."""
        await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.analytics,
            status=ConsentStatus.granted,
            version="1.0",
            tenant_id=test_user.tenant_id,
        )

        consent = await settings_service.get_user_consent(
            db, test_user.id, ConsentType.analytics
        )
        assert consent is not None
        assert consent.consent_type == ConsentType.analytics

        # Non-existent consent
        consent = await settings_service.get_user_consent(
            db, test_user.id, ConsentType.marketing
        )
        assert consent is None

    async def test_has_consent(self, db: AsyncSession, test_user: User):
        """Test checking if user has granted consent."""
        # No consent yet
        has = await settings_service.has_consent(db, test_user.id, ConsentType.analytics)
        assert has is False

        # Granted consent
        await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.analytics,
            status=ConsentStatus.granted,
            version="1.0",
            tenant_id=test_user.tenant_id,
        )
        has = await settings_service.has_consent(db, test_user.id, ConsentType.analytics)
        assert has is True

        # Denied consent
        await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.marketing,
            status=ConsentStatus.denied,
            version="1.0",
            tenant_id=test_user.tenant_id,
        )
        has = await settings_service.has_consent(db, test_user.id, ConsentType.marketing)
        assert has is False

        # Withdrawn consent
        await settings_service.upsert_consent(
            db,
            user_id=test_user.id,
            consent_type=ConsentType.third_party,
            status=ConsentStatus.withdrawn,
            version="1.0",
            tenant_id=test_user.tenant_id,
        )
        has = await settings_service.has_consent(db, test_user.id, ConsentType.third_party)
        assert has is False

    async def test_get_consent_config(self):
        """Test getting consent configuration."""
        config = await settings_service.get_consent_config()

        assert "required_consents" in config
        assert "optional_consents" in config
        assert "current_version" in config
        assert "policy_url" in config

        assert ConsentType.necessary in config["required_consents"]
        assert ConsentType.analytics in config["optional_consents"]
        assert ConsentType.marketing in config["optional_consents"]
        assert ConsentType.personalization in config["optional_consents"]
        assert ConsentType.third_party in config["optional_consents"]
        assert config["current_version"] == "1.0"


class TestConsentAPI:
    """Test consent API endpoints."""

    async def test_get_consent_config_endpoint(self, admin_client):
        """Test GET /admin/settings/consent/config endpoint."""
        response = await admin_client.get("/api/v1/admin/settings/consent/config")
        assert response.status_code == 200

        data = response.json()
        assert "required_consents" in data
        assert "optional_consents" in data
        assert "current_version" in data
        assert data["current_version"] == "1.0"
        assert "necessary" in data["required_consents"]

    async def test_record_my_consent(self, auth_client):
        """Test POST /admin/settings/consent/me endpoint."""
        payload = {
            "consent_type": "analytics",
            "status": "granted",
            "version": "1.0"
        }
        response = await auth_client.post("/api/v1/admin/settings/consent/me", json=payload)
        assert response.status_code == 201

        data = response.json()
        assert data["consent_type"] == "analytics"
        assert data["status"] == "granted"
        assert data["version"] == "1.0"

    async def test_get_my_consents(self, auth_client):
        """Test GET /admin/settings/consent/me endpoint."""
        # First record a consent
        await auth_client.post(
            "/api/v1/admin/settings/consent/me",
            json={"consent_type": "analytics", "status": "granted", "version": "1.0"}
        )

        response = await auth_client.get("/api/v1/admin/settings/consent/me")
        assert response.status_code == 200

        data = response.json()
        assert "items" in data
        assert data["total"] >= 1
        assert any(c["consent_type"] == "analytics" for c in data["items"])


class TestConsentSchemas:
    """Test consent Pydantic schemas."""

    def test_consent_record_create_schema(self):
        """Test ConsentRecordCreate schema validation."""
        from apps.settings.schemas import ConsentRecordCreate

        # Valid data
        data = ConsentRecordCreate(
            consent_type=ConsentType.analytics,
            status=ConsentStatus.granted,
            version="1.0",
            ip_address="127.0.0.1",
            user_agent="test-agent"
        )
        assert data.consent_type == ConsentType.analytics
        assert data.status == ConsentStatus.granted

    def test_consent_record_create_invalid_version(self):
        """Test ConsentRecordCreate rejects invalid version."""
        from apps.settings.schemas import ConsentRecordCreate
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            ConsentRecordCreate(
                consent_type=ConsentType.analytics,
                status=ConsentStatus.granted,
                version=""  # Empty version should fail
            )

    def test_consent_config_response_schema(self):
        """Test ConsentConfigResponse schema."""
        from apps.settings.schemas import ConsentConfigResponse

        config = ConsentConfigResponse()
        assert config.required_consents == [ConsentType.necessary]
        assert len(config.optional_consents) == 4
        assert config.current_version == "1.0"
