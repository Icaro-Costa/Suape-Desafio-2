from uuid import UUID
from fastapi import APIRouter, Depends, Request

from auth.dependencies import get_current_user
from rdos.schemas import (
    RdoCreate, RdoUpdate, RdoAutosave,
    AprovarSchema, ReprovarSchema, ReabrirSchema, ComentarioCreate,
)
from rdos import service
from rdos import state_machine

router = APIRouter()


@router.get("")
async def listar_rdos(obra_id: UUID, user=Depends(get_current_user)):
    return await service.listar_rdos(obra_id, user)


@router.post("", status_code=201)
async def criar_rdo(obra_id: UUID, body: RdoCreate, request: Request, user=Depends(get_current_user)):
    return await service.criar_rdo(obra_id, user, body.model_dump(), request)


@router.get("/{rdo_id}")
async def get_rdo(rdo_id: UUID, user=Depends(get_current_user)):
    return await service.get_rdo(rdo_id, user)


@router.patch("/{rdo_id}")
async def atualizar_rdo(rdo_id: UUID, body: RdoUpdate, request: Request, user=Depends(get_current_user)):
    return await service.atualizar_rdo(rdo_id, body.model_dump(exclude_none=True), user, request)


@router.patch("/{rdo_id}/autosave")
async def autosave_rdo(rdo_id: UUID, body: RdoAutosave, user=Depends(get_current_user)):
    return await service.autosave_rdo(rdo_id, body.model_dump(), user)


@router.delete("/{rdo_id}", status_code=204)
async def excluir_rdo(rdo_id: UUID, request: Request, user=Depends(get_current_user)):
    await service.excluir_rdo(rdo_id, user, request)


@router.post("/{rdo_id}/enviar")
async def enviar_rdo(rdo_id: UUID, request: Request, user=Depends(get_current_user)):
    return await state_machine.enviar_para_revisao(rdo_id, user, request)


@router.post("/{rdo_id}/aprovar")
async def aprovar_rdo(rdo_id: UUID, body: AprovarSchema, request: Request, user=Depends(get_current_user)):
    return await state_machine.aprovar_rdo(rdo_id, user, request, body.comentario)


@router.post("/{rdo_id}/reprovar")
async def reprovar_rdo(rdo_id: UUID, body: ReprovarSchema, request: Request, user=Depends(get_current_user)):
    return await state_machine.reprovar_rdo(rdo_id, user, request, body.comentario)


@router.post("/{rdo_id}/reabrir")
async def reabrir_rdo(rdo_id: UUID, body: ReabrirSchema, request: Request, user=Depends(get_current_user)):
    return await state_machine.reabrir_rdo(rdo_id, user, request, body.justificativa)


@router.get("/{rdo_id}/historico")
async def historico_rdo(rdo_id: UUID, user=Depends(get_current_user)):
    return await service.listar_historico(rdo_id)


@router.get("/{rdo_id}/comentarios")
async def listar_comentarios(rdo_id: UUID, user=Depends(get_current_user)):
    return await service.listar_comentarios(rdo_id)


@router.post("/{rdo_id}/comentarios", status_code=201)
async def criar_comentario(rdo_id: UUID, body: ComentarioCreate, request: Request, user=Depends(get_current_user)):
    return await service.criar_comentario(rdo_id, user, body.texto, body.tipo, request)
