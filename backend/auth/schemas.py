from typing import Optional

from pydantic import BaseModel, EmailStr


class LoginSchema(BaseModel):
    email: EmailStr
    password: str
    totp_code: Optional[str] = None   # obrigatório se MFA habilitado


class MFAVerifySchema(BaseModel):
    codigo: str
