from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from jose import JWTError, jwt

from config import settings

ALGORITHM = "HS256"


def criar_jwt(user: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub":       str(user["id"]),
        "app_role":  user["role"],
        "email":     user["email"],
        "is_active": user["is_active"],
        "iat":       now,
        "exp":       now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def verify_jwt(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido ou expirado")
