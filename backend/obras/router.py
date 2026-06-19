from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException

from auth.dependencies import get_current_user
from obras.schemas import (
    ObraCreate, ObraUpdate, VincularUsuarioSchema,
    CampoConfigUpdate, ProrrogarObraSchema,
)
from obras import service

router = APIRouter()


@router.get("")
async def listar_obras(user=Depends(get_current_user)):
    return await service.listar_obras(user)


@router.post("", status_code=201)
async def criar_obra(body: ObraCreate, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    return await service.criar_obra(body.model_dump(), user["id"])


@router.get("/{obra_id}")
async def get_obra(obra_id: UUID, user=Depends(get_current_user)):
    return await service.get_obra(obra_id)


@router.patch("/{obra_id}")
async def atualizar_obra(obra_id: UUID, body: ObraUpdate, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    return await service.atualizar_obra(obra_id, body.model_dump(exclude_none=True), user)


@router.delete("/{obra_id}", status_code=204)
async def deletar_obra(obra_id: UUID, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    await service.deletar_obra(obra_id, user)


@router.get("/{obra_id}/usuarios")
async def listar_usuarios_obra(obra_id: UUID, user=Depends(get_current_user)):
    return await service.listar_usuarios_obra(obra_id)


@router.post("/{obra_id}/usuarios", status_code=201)
async def vincular_usuario(obra_id: UUID, body: VincularUsuarioSchema, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    await service.vincular_usuario(obra_id, body.user_id, body.role, user)
    return {"status": "vinculado"}


@router.delete("/{obra_id}/usuarios/{user_id}", status_code=204)
async def revogar_usuario(obra_id: UUID, user_id: UUID, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    await service.revogar_usuario(obra_id, user_id, user)


@router.get("/{obra_id}/campos")
async def listar_campos(obra_id: UUID, user=Depends(get_current_user)):
    return await service.listar_campos(obra_id)


@router.post("/{obra_id}/campos", status_code=201)
async def criar_campo(obra_id: UUID, body: CampoConfigUpdate, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    await service.upsert_campo(obra_id, body.model_dump(), user["id"])
    return {"status": "campo_criado"}


@router.patch("/{obra_id}/prorrogar")
async def prorrogar_obra(obra_id: UUID, body: ProrrogarObraSchema, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    await service.prorrogar_obra(obra_id, body.nova_data_fim, user)
    return {"status": "prorrogada"}
