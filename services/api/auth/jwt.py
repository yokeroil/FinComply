from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import jwt, JWTError
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from shared.config import get_settings

bearer = HTTPBearer(auto_error=False)


def create_access_token(user_id: str, username: str, role: str, desk: Optional[str] = None) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "desk": desk,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


class CurrentUser:
    def __init__(self, user_id: str, username: str, role: str, desk: Optional[str]):
        self.user_id = user_id
        self.username = username
        self.role = role
        self.desk = desk


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(401, "Not authenticated")
    settings = get_settings()
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return CurrentUser(
            user_id=payload["sub"],
            username=payload["username"],
            role=payload["role"],
            desk=payload.get("desk"),
        )
    except JWTError:
        raise HTTPException(401, "Invalid or expired token")
