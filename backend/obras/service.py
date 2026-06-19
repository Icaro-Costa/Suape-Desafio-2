from typing import Optional, List
from uuid import UUID
from datetime import date
from fastapi import HTTPException

from database import db


async def listar_obras(user: dict) -> list:
    if user["role"] == "super_admin":
        rows = await db.fetchall(
            """SELECT id, numero_contrato, objeto_contratual, empresa_contratada,
                      responsavel_empresa, fiscal_suape_id, fiscal_externo_id,
                      data_inicio, data_fim, vigencia_status, created_at
               FROM obras WHERE deleted_at IS NULL ORDER BY created_at DESC"""
        )
    elif user["role"] == "admin":
        rows = await db.fetchall(
            """SELECT DISTINCT o.id, o.numero_contrato, o.objeto_contratual, o.empresa_contratada,
                      o.responsavel_empresa, o.fiscal_suape_id, o.fiscal_externo_id,
                      o.data_inicio, o.data_fim, o.vigencia_status, o.created_at
               FROM obras o
               JOIN admin_escopo ae ON ae.obra_id = o.id
               WHERE ae.admin_id=$1 AND ae.revoked_at IS NULL AND o.deleted_at IS NULL
               ORDER BY o.created_at DESC""",
            user["id"],
        )
    else:
        rows = await db.fetchall(
            """SELECT DISTINCT o.id, o.numero_contrato, o.objeto_contratual, o.empresa_contratada,
                      o.responsavel_empresa, o.fiscal_suape_id, o.fiscal_externo_id,
                      o.data_inicio, o.data_fim, o.vigencia_status, o.created_at
               FROM obras o
               JOIN user_obra_permissao uop ON uop.obra_id = o.id
               WHERE uop.user_id=$1 AND uop.revoked_at IS NULL AND o.deleted_at IS NULL
               ORDER BY o.created_at DESC""",
            user["id"],
        )
    return [dict(r) for r in rows]


async def criar_obra(data: dict, user_id: UUID) -> dict:
    existente = await db.fetchone(
        "SELECT id FROM obras WHERE numero_contrato=$1", data["numero_contrato"]
    )
    if existente:
        raise HTTPException(409, "Número de contrato já cadastrado")

    row = await db.fetchone(
        """INSERT INTO obras
           (numero_contrato, objeto_contratual, empresa_contratada, responsavel_empresa,
            fiscal_suape_id, fiscal_externo_id, data_inicio, data_fim, created_by)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
           RETURNING id, numero_contrato, objeto_contratual, empresa_contratada,
                     responsavel_empresa, fiscal_suape_id, fiscal_externo_id,
                     data_inicio, data_fim, vigencia_status, created_at""",
        data["numero_contrato"], data["objeto_contratual"],
        data["empresa_contratada"], data["responsavel_empresa"],
        str(data["fiscal_suape_id"]) if data.get("fiscal_suape_id") else None,
        str(data["fiscal_externo_id"]) if data.get("fiscal_externo_id") else None,
        data.get("data_inicio"), data.get("data_fim"), str(user_id),
    )
    return dict(row)


async def get_obra(obra_id: UUID) -> dict:
    row = await db.fetchone(
        """SELECT id, numero_contrato, objeto_contratual, empresa_contratada,
                  responsavel_empresa, fiscal_suape_id, fiscal_externo_id,
                  data_inicio, data_fim, vigencia_status, created_at
           FROM obras WHERE id=$1 AND deleted_at IS NULL""",
        obra_id,
    )
    if not row:
        raise HTTPException(404, "Obra não encontrada")
    return dict(row)


async def atualizar_obra(obra_id: UUID, data: dict, user: dict) -> dict:
    await _validar_admin_obra(user, obra_id)
    campos = {k: v for k, v in data.items() if v is not None}
    if not campos:
        return await get_obra(obra_id)

    sets = ", ".join(f"{k}=${i+2}" for i, k in enumerate(campos.keys()))
    vals = list(campos.values())
    row = await db.fetchone(
        f"""UPDATE obras SET {sets} WHERE id=$1 AND deleted_at IS NULL
            RETURNING id, numero_contrato, objeto_contratual, empresa_contratada,
                      responsavel_empresa, fiscal_suape_id, fiscal_externo_id,
                      data_inicio, data_fim, vigencia_status, created_at""",
        obra_id, *vals,
    )
    if not row:
        raise HTTPException(404, "Obra não encontrada")
    return dict(row)


async def deletar_obra(obra_id: UUID, user: dict):
    await _validar_admin_obra(user, obra_id)
    await db.execute(
        "UPDATE obras SET deleted_at=now(), deleted_by=$1 WHERE id=$2",
        user["id"], obra_id,
    )


async def listar_usuarios_obra(obra_id: UUID) -> list:
    rows = await db.fetchall(
        """SELECT uop.id, uop.user_id, u.nome, u.email, uop.role, uop.granted_at, uop.revoked_at
           FROM user_obra_permissao uop
           JOIN public.users u ON u.id = uop.user_id
           WHERE uop.obra_id=$1
           ORDER BY uop.granted_at DESC""",
        obra_id,
    )
    return [dict(r) for r in rows]


async def vincular_usuario(obra_id: UUID, user_id: UUID, role: str, admin: dict):
    await _validar_admin_obra(admin, obra_id)
    await db.execute(
        """INSERT INTO user_obra_permissao (user_id, obra_id, role, granted_by)
           VALUES ($1, $2, $3, $4)
           ON CONFLICT DO NOTHING""",
        user_id, obra_id, role, admin["id"],
    )


async def revogar_usuario(obra_id: UUID, user_id: UUID, admin: dict):
    await _validar_admin_obra(admin, obra_id)
    await db.execute(
        """UPDATE user_obra_permissao SET revoked_at=now()
           WHERE obra_id=$1 AND user_id=$2 AND revoked_at IS NULL""",
        obra_id, user_id,
    )


async def listar_campos(obra_id: UUID) -> list:
    rows = await db.fetchall(
        """SELECT id, campo_nome, campo_label, campo_tipo, obrigatorio, visivel, ordem, opcoes
           FROM obra_campos_config WHERE obra_id=$1 ORDER BY ordem""",
        obra_id,
    )
    return [dict(r) for r in rows]


async def upsert_campo(obra_id: UUID, data: dict, user_id: UUID):
    await db.execute(
        """INSERT INTO obra_campos_config
           (obra_id, campo_nome, campo_label, campo_tipo, obrigatorio, visivel, ordem, opcoes, created_by)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
           ON CONFLICT DO NOTHING""",
        obra_id, data["campo_nome"], data["campo_label"], data["campo_tipo"],
        data.get("obrigatorio", False), data.get("visivel", True),
        data.get("ordem", 0), data.get("opcoes"), str(user_id),
    )


async def prorrogar_obra(obra_id: UUID, nova_data_fim: date, user: dict):
    await _validar_admin_obra(user, obra_id)
    if nova_data_fim <= date.today():
        raise HTTPException(400, "Nova data de fim deve ser futura")
    await db.execute(
        """UPDATE obras SET data_fim=$1, vigencia_status='ativa',
           bloqueada_por=NULL, bloqueada_at=NULL WHERE id=$2""",
        nova_data_fim, obra_id,
    )


async def _validar_admin_obra(user: dict, obra_id: UUID):
    if user["role"] == "super_admin":
        return
    if user["role"] != "admin":
        raise HTTPException(403, "Sem permissão")
    escopo = await db.fetchone(
        "SELECT 1 FROM admin_escopo WHERE admin_id=$1 AND obra_id=$2 AND revoked_at IS NULL",
        user["id"], obra_id,
    )
    if not escopo:
        raise HTTPException(403, "Obra fora do seu escopo")
