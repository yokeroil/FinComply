from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from shared.database import get_db
from shared.models import User
from shared.schemas import LoginRequest, LoginResponse
from auth.jwt import create_access_token

router = APIRouter()


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == req.username, User.is_active == True))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(401, "Invalid username or password")
    token = create_access_token(str(user.id), user.username, user.role, user.desk)
    return LoginResponse(
        access_token=token,
        user_id=str(user.id),
        username=user.username,
        role=user.role,
        desk=user.desk,
    )
