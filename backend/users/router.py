from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException

from auth.dependencies import get_current_user, tem_capacidade, CAPACIDADES_LABELS
from users.schemas import UserCreate, UserUpdate, UserResponse, EscopoCreate, PermissoesExtraUpdate
from users import service

router = APIRouter()


@router.get("/capacidades-disponiveis")
async def capacidades_disponiveis(user=Depends(get_current_user)):
    return [{"chave": chave, "label": label} for chave, label in CAPACIDADES_LABELS.items()]


@router.get("", response_model=list)
async def listar_usuarios(user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão")
    return await service.listar_usuarios(user)


@router.post("", status_code=201)
async def criar_usuario(body: UserCreate, user=Depends(get_current_user)):
    if not tem_capacidade(user, "gerenciar_usuarios"):
        raise HTTPException(403, "Sem permissão")
    return await service.criar_usuario(body.model_dump(), user["id"])


@router.get("/{user_id}")
async def get_usuario(user_id: UUID, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin") and str(user["id"]) != str(user_id):
        raise HTTPException(403, "Sem permissão")
    return await service.get_usuario(user_id)


@router.patch("/{user_id}/ativar")
async def ativar_usuario(user_id: UUID, user=Depends(get_current_user)):
    await service.ativar_usuario(user_id, user)
    return {"status": "ativado"}


@router.patch("/{user_id}/desativar")
async def desativar_usuario(user_id: UUID, user=Depends(get_current_user)):
    await service.desativar_usuario(user_id, user)
    return {"status": "desativado"}


@router.patch("/{user_id}/desbloquear")
async def desbloquear_usuario(user_id: UUID, user=Depends(get_current_user)):
    if not tem_capacidade(user, "desativar_usuarios"):
        raise HTTPException(403, "Sem permissão")
    from database import db
    await db.execute("UPDATE public.users SET is_active=true WHERE id=$1", user_id)
    await db.execute(
        "DELETE FROM login_tentativas WHERE email=(SELECT email FROM public.users WHERE id=$1)",
        user_id,
    )
    return {"status": "desbloqueado"}


@router.post("/{user_id}/escopo")
async def definir_escopo(user_id: UUID, body: EscopoCreate, user=Depends(get_current_user)):
    if user["role"] != "super_admin":
        raise HTTPException(403, "Apenas super_admin pode definir escopo")
    await service.definir_escopo(user_id, body.obra_id, user["id"])
    return {"status": "escopo_definido"}


@router.get("/{user_id}/permissoes")
async def listar_permissoes(user_id: UUID, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin") and str(user["id"]) != str(user_id):
        raise HTTPException(403, "Sem permissão")
    return await service.listar_permissoes(user_id)


@router.get("/{user_id}/permissoes-extra")
async def get_permissoes_extra(user_id: UUID, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin") and str(user["id"]) != str(user_id):
        raise HTTPException(403, "Sem permissão")
    return await service.get_permissoes_extra(user_id)


@router.patch("/{user_id}/permissoes-extra")
async def definir_permissoes_extra(user_id: UUID, body: PermissoesExtraUpdate, user=Depends(get_current_user)):
    return await service.definir_permissoes_extra(user_id, body.permissoes, user)
