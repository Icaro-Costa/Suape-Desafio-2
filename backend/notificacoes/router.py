from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from auth.dependencies import get_current_user
from notificacoes import service

router = APIRouter()


class RegistrarDispositivoSchema(BaseModel):
    token_fcm: str
    plataforma: str = "android"
    dispositivo_id: str


@router.post("/dispositivos", status_code=201)
async def registrar_dispositivo(body: RegistrarDispositivoSchema, user=Depends(get_current_user)):
    await service.registrar_dispositivo(user["id"], body.token_fcm, body.plataforma, body.dispositivo_id)
    return {"status": "registrado"}


@router.delete("/dispositivos/{dispositivo_id}", status_code=204)
async def remover_dispositivo(dispositivo_id: str, user=Depends(get_current_user)):
    await service.remover_dispositivo(user["id"], dispositivo_id)


@router.get("")
async def listar_notificacoes(apenas_nao_lidas: bool = False, user=Depends(get_current_user)):
    return await service.listar_notificacoes(user["id"], apenas_nao_lidas)


@router.patch("/{notificacao_id}/lida", status_code=204)
async def marcar_lida(notificacao_id: UUID, user=Depends(get_current_user)):
    await service.marcar_lida(notificacao_id, user["id"])


@router.get("/pendencias")
async def pendencias(user=Depends(get_current_user)):
    return await service.contar_pendencias(user["id"])
