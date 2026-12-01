"""Debug script for RBAC test_create_role 500 error."""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from api.app import app
from core.config import settings
from core.database import get_db, Base
from apps.auth.models import User
from apps.auth.dependencies import get_current_user
from apps.rbac.service import create_default_roles
from core.security import create_access_token
from datetime import timedelta


async def main():
    # Create engine & tables
    engine = create_async_engine(settings.database_url, echo=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    sm = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Seed roles
    async with sm() as session:
        async with session.begin():
            await create_default_roles(session)

    # Create test user
    async with sm() as session:
        async with session.begin():
            test_user = User(name="admin", email="admin@test.com", role="admin")
            session.add(test_user)
            await session.flush()

    # Create token
    token = create_access_token("admin@test.com", expires_delta=timedelta(hours=1))

    # Setup overrides
    async def _test_get_db():
        async with sm() as s:
            async with s.begin():
                try:
                    yield s
                except Exception:
                    await s.rollback()
                    raise

    app.dependency_overrides[get_db] = _test_get_db
    app.dependency_overrides[get_current_user] = lambda: test_user  # type: ignore

    # Make request
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/api/v1/rbac/roles",
            json={"name": "custom_role", "description": "A custom role"},
            headers={"Authorization": f"Bearer {token}"},
        )
        print(f"Status: {r.status_code}")
        print(f"Body: {r.text}")

    app.dependency_overrides.clear()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())