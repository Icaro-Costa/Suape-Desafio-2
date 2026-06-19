from typing import Optional, List, Dict
from uuid import UUID
from fastapi import HTTPException

from database import db
from auth.service import hash_senha
from auth.dependencies import tem_capacidade, CAPACIDADES_VALIDAS


async def criar_usuario(data: dict, admin_id: UUID) -> dict:
    existente = await db.fetchone(
        "SELECT id FROM public.users WHERE email=$1", data["email"]
    )
    if existente:
        raise HTTPException(409, "E-mail já cadastrado")

    user = await db.fetchone(
        """INSERT INTO public.users (nome, email, password_hash, role, is_active, created_by)
           VALUES ($1, $2, $3, $4, false, $5)
           RETURNING id, nome, email, role, is_active, created_at, permissoes_extra""",
        data["nome"], data["email"],
        hash_senha(data["password"]),
        data["role"], str(admin_id),
    )
    return dict(user)


async def listar_usuarios(admin: dict) -> list:
    if admin["role"] == "super_admin":
        rows = await db.fetchall(
            """SELECT id, nome, email, role, is_active, created_at, deleted_at, permissoes_extra
               FROM public.users ORDER BY nome"""
        )
    elif admin["role"] == "admin":
        rows = await db.fetchall(
            """SELECT DISTINCT u.id, u.nome, u.email, u.role, u.is_active, u.created_at, u.deleted_at, u.permissoes_extra
               FROM public.users u
               JOIN user_obra_permissao uop ON uop.user_id = u.id
               JOIN admin_escopo ae ON ae.obra_id = uop.obra_id
               WHERE ae.admin_id = $1 AND ae.revoked_at IS NULL
               ORDER BY u.nome""",
            admin["id"],
        )
    else:
        raise HTTPException(403, "Sem permissão")
    return [dict(r) for r in rows]


async def get_usuario(user_id: UUID) -> dict:
    row = await db.fetchone(
        "SELECT id, nome, email, role, is_active, created_at, deleted_at, permissoes_extra FROM public.users WHERE id=$1",
        user_id,
    )
    if not row:
        raise HTTPException(404, "Usuário não encontrado")
    return dict(row)


async def ativar_usuario(user_id: UUID, admin: dict):
    if not tem_capacidade(admin, "desativar_usuarios"):
        raise HTTPException(403, "Sem permissão para ativar usuários")
    await db.execute("UPDATE public.users SET is_active=true WHERE id=$1", user_id)


async def desativar_usuario(user_id: UUID, admin: dict):
    if not tem_capacidade(admin, "desativar_usuarios"):
        raise HTTPException(403, "Sem permissão para desativar usuários")
    if str(admin["id"]) == str(user_id):
        raise HTTPException(400, "Você não pode desativar sua própria conta")
    await db.execute(
        "UPDATE public.users SET is_active=false, deleted_at=now(), deleted_by=$1 WHERE id=$2",
        admin["id"], user_id,
    )


async def get_permissoes_extra(user_id: UUID) -> dict:
    row = await db.fetchone("SELECT permissoes_extra FROM public.users WHERE id=$1", user_id)
    if not row:
        raise HTTPException(404, "Usuário não encontrado")
    return row["permissoes_extra"] or {}


async def definir_permissoes_extra(user_id: UUID, permissoes: Dict[str, Optional[bool]], actor: dict) -> dict:
    if not tem_capacidade(actor, "gerenciar_permissoes"):
        raise HTTPException(403, "Sem permissão para gerenciar permissões de outros usuários")

    invalidas = set(permissoes.keys()) - CAPACIDADES_VALIDAS
    if invalidas:
        raise HTTPException(422, f"Capacidades inválidas: {sorted(invalidas)}")

    usuario = await db.fetchone("SELECT permissoes_extra FROM public.users WHERE id=$1", user_id)
    if not usuario:
        raise HTTPException(404, "Usuário não encontrado")

    atual = dict(usuario["permissoes_extra"] or {})
    for chave, valor in permissoes.items():
        if valor is None:
            atual.pop(chave, None)
        else:
            atual[chave] = bool(valor)

    row = await db.fetchone(
        "UPDATE public.users SET permissoes_extra=$1 WHERE id=$2 RETURNING id, permissoes_extra",
        atual, user_id,
    )
    return dict(row)


async def definir_escopo(admin_id: UUID, obra_id: UUID, super_admin_id: UUID):
    await db.execute(
        """INSERT INTO admin_escopo (admin_id, obra_id, granted_by)
           VALUES ($1, $2, $3)
           ON CONFLICT DO NOTHING""",
        admin_id, obra_id, super_admin_id,
    )


async def listar_permissoes(user_id: UUID) -> list:
    rows = await db.fetchall(
        """SELECT id, user_id, obra_id, role, granted_at, revoked_at
           FROM user_obra_permissao WHERE user_id=$1 ORDER BY granted_at DESC""",
        user_id,
    )
    return [dict(r) for r in rows]
