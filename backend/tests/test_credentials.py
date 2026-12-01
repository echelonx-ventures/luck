"""Test-only credentials — no real secrets.

These constants are used by the test suite to register / log in test users.
They are intentionally simple and **never** used in production.
"""

# Test user (regular role)
TEST_EMAIL = "test@example.com"
TEST_USER_EMAIL = "user@example.com"
TEST_USER_PASSWORD = "TestUser@123"

# Admin user
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "Admin@123"

# Auth-test fixture users
AUTH_USER_EMAIL = "auth_user@test.com"
AUTH_USER_PASSWORD = "Auth@123"

ADMIN_CLIENT_EMAIL = "admin_user@test.com"
ADMIN_CLIENT_PASSWORD = "AdminClient@123"

# Rate-limit tests
RATELIMIT_EMAIL = "ratelimit@test.com"
RATELIMIT_PASSWORD = "RateLimit@123"

# Password-change tests
OLD_PASSWORD = "OldPass@123"
NEW_PASSWORD = "NewPass@123"

# Tenant non-admin user
TENANT_USER_EMAIL = "usernonadmin@test.com"
TENANT_USER_PASSWORD = "TenantUser@123"

# Per-test fixture passwords (each test function uses a unique one)
LOGIN_PASSWORD = "LoginPass@123"
RIGHT_PASSWORD = "RightPass@123"
WRONG_PASSWORD = "WrongPass@123"
NOPE_PASSWORD = "Nope@123"
ME_PASSWORD = "MePass@123"
REG_PASSWORD = "RegPass@123"

# Generic fallback used by any test needing a random user password
DEFAULT_TEST_PASSWORD = "Default@123"
