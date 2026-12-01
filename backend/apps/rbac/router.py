"""RBAC FastAPI router — roles and permissions endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from core.database import get_db
from core.errors import AppError, ConflictError, NotFoundError
from core.pagination import PaginatedResponse

from .models import Permission, Role
from .schemas import (
    AssignPermissionRequest,
    PermissionCreate,
    PermissionResponse,
    PermissionRef,
    RoleCreate,
    RoleResponse,
    RoleUpdate,
)
from .service import (
    assign_permission,
    check_permission,
    create_permission,
    create_role,
    delete_role,
    get_permission,
    get_role,
    get_user_permissions,
    list_permissions,
    list_roles,
    remove_permission,
    update_role,
)


router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers: serialise ORM entities to Pydantic models
# ---------------------------------------------------------------------------
def _role_to_response(role: Role) -> RoleResponse:
    return RoleResponse(
        id=str(role.id),
        name=role.name,
        description=role.description,
        is_system=role.is_system,
        is_active=role.is_active,
        permissions=[
            PermissionRef(id=str(p.id), name=p.name, description=p.description)
            for p in role.permissions
        ],
    )


def _perm_response(perm: Permission) -> PermissionResponse:
    from .schemas import RoleRef

    return PermissionResponse(
        id=str(perm.id),
        name=perm.name,
        description=perm.description,
        roles=[RoleRef(id=str(r.id), name=r.name) for r in perm.roles],
    )


# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------
@router.get("/roles", response_model=PaginatedResponse[RoleResponse])
async def list_roles_endpoint(
    page: int = 1,
    per_page: int = 20,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[RoleResponse]:
    roles = await list_roles(db)
    for r in roles:
        await db.refresh(r, ['permissions'])
    items = [_role_to_response(r) for r in roles]
    return PaginatedResponse.create(items, len(roles), page, per_page)


@router.post("/roles", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
async def create_role_endpoint(
    data: RoleCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RoleResponse:
    ok = await check_permission(db, user.id, "user:write")
    if not ok:
        raise HTTPException(status_code=403, detail="Forbidden: role creation requires admin permission")

    role = await create_role(db, name=data.name, description=data.description)
    await db.refresh(role, ['permissions'])
    return _role_to_response(role)


@router.get("/roles/{role_id}", response_model=RoleResponse)
async def get_role_endpoint(role_id: str, db: AsyncSession = Depends(get_db)) -> RoleResponse:
    role = await get_role(db, role_id)
    await db.refresh(role, ['permissions'])
    return _role_to_response(role)


@router.put("/roles/{role_id}", response_model=RoleResponse)
async def update_role_endpoint(
    role_id: str,
    data: RoleUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> RoleResponse:
    ok = await check_permission(db, user.id, "user:write")
    if not ok:
        raise HTTPException(status_code=403, detail="Forbidden: role update requires admin permission")

    role = await update_role(
        db,
        role_id,
        name=data.name,
        description=data.description,
        is_active=data.is_active,
    )
    await db.refresh(role, ['permissions'])
    return _role_to_response(role)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role_endpoint(
    role_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ok = await check_permission(db, user.id, "user:write")
    if not ok:
        raise HTTPException(status_code=403, detail="Forbidden: role deletion requires admin permission")

    try:
        await delete_role(db, role_id)
    except AppError as exc:
        raise HTTPException(status_code=403, detail=exc.message)


# ---------------------------------------------------------------------------
# Role permissions
# ---------------------------------------------------------------------------
@router.get("/roles/{role_id}/permissions", response_model=List[PermissionRef])
async def get_role_permissions(role_id: str, db: AsyncSession = Depends(get_db)) -> List[PermissionRef]:
    role = await get_role(db, role_id)
    await db.refresh(role, ['permissions'])
    return [PermissionRef(id=str(p.id), name=p.name, description=p.description) for p in role.permissions]


@router.post("/roles/{role_id}/permissions", status_code=status.HTTP_201_CREATED)
async def assign_role_permission(
    role_id: str,
    data: AssignPermissionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    ok = await check_permission(db, user.id, "user:write")
    if not ok:
        raise HTTPException(status_code=403, detail="Forbidden: permission assignment requires admin permission")

    try:
        await assign_permission(db, data.role_id, data.permission_id)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.message)


@router.delete("/roles/{role_id}/permissions/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_role_permission(
    role_id: str,
    permission_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ok = await check_permission(db, user.id, "user:write")
    if not ok:
        raise HTTPException(status_code=403, detail="Forbidden: permission removal requires admin permission")

    try:
        await remove_permission(db, role_id, permission_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message)


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------
@router.get("/permissions", response_model=PaginatedResponse[PermissionResponse])
async def list_permissions_endpoint(
    page: int = 1,
    per_page: int = 20,
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[PermissionResponse]:
    perms = await list_permissions(db)
    for p in perms:
        await db.refresh(p, ['roles'])
    items = [_perm_response(p) for p in perms]
    return PaginatedResponse.create(items, len(perms), page, per_page)


@router.post("/permissions", response_model=PermissionResponse, status_code=status.HTTP_201_CREATED)
async def create_permission_endpoint(
    data: PermissionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PermissionResponse:
    ok = await check_permission(db, user.id, "user:write")
    if not ok:
        raise HTTPException(status_code=403, detail="Forbidden: permission creation requires admin permission")

    try:
        perm = await create_permission(db, name=data.name, description=data.description)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.message)

    await db.refresh(perm, ['roles'])
    return _perm_response(perm)


# ---------------------------------------------------------------------------
# User's own permissions
# ---------------------------------------------------------------------------
@router.get("/me/permissions")
async def my_permissions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    perms = await get_user_permissions(db, user.id)
    return {"permissions": [p.name for p in perms]}
