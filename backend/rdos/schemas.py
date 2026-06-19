from typing import Optional, List, Any
from uuid import UUID
from datetime import date, datetime
from pydantic import BaseModel


class RdoCreate(BaseModel):
    data_referencia: Optional[date] = None  # default = hoje no servidor
    origem_criacao: str = "online"


class RdoUpdate(BaseModel):
    atividades_executadas: Optional[str] = None
    condicao_climatica: Optional[str] = None
    efetivo: Optional[Any] = None
    equipamentos: Optional[Any] = None
    ocorrencias: Optional[str] = None
    paralisacoes: Optional[str] = None
    nao_conformidades: Optional[str] = None
    comentarios: Optional[str] = None
    campos_extras: Optional[Any] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class RdoAutosave(RdoUpdate):
    autosave_versao: int = 0


class EnviarRevisaoSchema(BaseModel):
    pass


class AprovarSchema(BaseModel):
    comentario: Optional[str] = None


class ReprovarSchema(BaseModel):
    comentario: str


class ReabrirSchema(BaseModel):
    justificativa: str


class ComentarioCreate(BaseModel):
    texto: str
    tipo: str = "comentario"
