"""
Sincronização offline: cliente envia fila de operações locais, servidor retorna estado atual.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from auth.dependencies import get_current_user
from sync import service

router = APIRouter()


class OperacaoSync(BaseModel):
    local_id: str
    entidade: str         # rdo | midia | comentario
    operacao: str         # create | update | delete
    payload: Any
    dispositivo_id: str
    timestamp_local: str  # ISO8601


class SyncBatchSchema(BaseModel):
    operacoes: List[OperacaoSync]
    dispositivo_id: str


@router.post("")
async def sincronizar(body: SyncBatchSchema, user=Depends(get_current_user)):
    return await service.processar_batch(user, body.operacoes, body.dispositivo_id)


@router.get("/estado")
async def estado_sync(dispositivo_id: str, user=Depends(get_current_user)):
    return await service.get_estado(user["id"], dispositivo_id)
