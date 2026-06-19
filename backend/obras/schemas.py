from typing import Optional, List
from uuid import UUID
from datetime import date, datetime
from pydantic import BaseModel


class ObraCreate(BaseModel):
    numero_contrato: str
    objeto_contratual: str
    empresa_contratada: str
    responsavel_empresa: str
    fiscal_suape_id: Optional[UUID] = None
    fiscal_externo_id: Optional[UUID] = None
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None


class ObraUpdate(BaseModel):
    objeto_contratual: Optional[str] = None
    empresa_contratada: Optional[str] = None
    responsavel_empresa: Optional[str] = None
    fiscal_suape_id: Optional[UUID] = None
    fiscal_externo_id: Optional[UUID] = None
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None


class ObraResponse(BaseModel):
    id: UUID
    numero_contrato: str
    objeto_contratual: str
    empresa_contratada: str
    responsavel_empresa: str
    fiscal_suape_id: Optional[UUID] = None
    fiscal_externo_id: Optional[UUID] = None
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    vigencia_status: str
    created_at: datetime


class VincularUsuarioSchema(BaseModel):
    user_id: UUID
    role: str


class CampoConfigUpdate(BaseModel):
    campo_nome: str
    campo_label: str
    campo_tipo: str
    obrigatorio: bool = False
    visivel: bool = True
    ordem: int = 0
    opcoes: Optional[dict] = None


class ProrrogarObraSchema(BaseModel):
    nova_data_fim: date
