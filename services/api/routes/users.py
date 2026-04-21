import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from shared.database import get_db
from shared.models import User
from shared.schemas import UserOut, UserCreate
from auth.rbac import require_permission
from auth.jwt import CurrentUser

router = APIRouter()


@router.get("", response_model=list[UserOut])
async def list_users(
    user: CurrentUser = require_permission("*"),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(User).order_by(User.username))).scalars().all()
    return [UserOut(
        id=u.id, username=u.username, email=u.email, role=u.role,
        desk=u.desk, is_active=u.is_active, created_at=u.created_at,
    ) for u in rows]


@router.post("", response_model=UserOut)
async def create_user(
    req: UserCreate,
    actor: CurrentUser = require_permission("*"),
    db: AsyncSession = Depends(get_db),
):
    u = User(username=req.username, email=req.email, role=req.role, desk=req.desk)
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return UserOut(
        id=u.id, username=u.username, email=u.email, role=u.role,
        desk=u.desk, is_active=u.is_active, created_at=u.created_at,
    )
