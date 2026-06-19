from typing import Optional, List, Dict
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    nome: str
    email: EmailStr
    password: str
    role: str


class UserUpdate(BaseModel):
    nome: Optional[str] = None
    email: Optional[EmailStr] = None


class UserResponse(BaseModel):
    id: UUID
    nome: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    deleted_at: Optional[datetime] = None
    permissoes_extra: Dict[str, bool] = {}


class EscopoCreate(BaseModel):
    obra_id: UUID


class PermissaoCreate(BaseModel):
    user_id: UUID
    obra_id: UUID
    role: str


class PermissaoResponse(BaseModel):
    id: UUID
    user_id: UUID
    obra_id: UUID
    role: str
    granted_at: datetime
    revoked_at: Optional[datetime] = None


class AtivarSchema(BaseModel):
    pass


class PermissoesExtraUpdate(BaseModel):
    # true concede, false revoga (mesmo que o cargo padrão permita), null reseta para o padrão do cargo
    permissoes: Dict[str, Optional[bool]]
