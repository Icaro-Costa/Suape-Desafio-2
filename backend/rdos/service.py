from typing import Optional
from uuid import UUID
from datetime import date
from fastapi import HTTPException, Request

from database import db, db_session_com_contexto
from auth.dependencies import get_role_na_obra


async def listar_rdos(obra_id: UUID, user: dict) -> list:
    rows = await db.fetchall(
        """SELECT id, obra_id, numero_sequencial, numero_legivel, data_referencia,
                  status, atividades_executadas, latitude, longitude,
                  created_by, created_at, deleted_at, is_atrasado, current_version_id
           FROM rdos
           WHERE obra_id=$1 AND deleted_at IS NULL
           ORDER BY data_referencia DESC""",
        obra_id,
    )
    return [dict(r) for r in rows]


async def criar_rdo(obra_id: UUID, user: dict, data: dict, request: Request) -> dict:
    role_na_obra = await get_role_na_obra(user, obra_id)
    if role_na_obra not in ("fornecedor",) and user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Apenas fornecedor pode criar RDO")

    data_ref = data.get("data_referencia") or date.today()

    existente = await db.fetchone(
        "SELECT id FROM rdos WHERE obra_id=$1 AND data_referencia=$2 AND deleted_at IS NULL",
        obra_id, data_ref,
    )
    if existente:
        raise HTTPException(409, f"Já existe um RDO para esta obra em {data_ref}")

    # Próximo número sequencial
    numero = await db.fetchval(
        """INSERT INTO obra_rdo_sequencia (obra_id, ultimo) VALUES ($1, 1)
           ON CONFLICT (obra_id) DO UPDATE SET ultimo = obra_rdo_sequencia.ultimo + 1
           RETURNING ultimo""",
        obra_id,
    )

    async with db_session_com_contexto(user, request) as conn:
        row = await conn.fetchrow(
            """INSERT INTO rdos
               (obra_id, numero_sequencial, data_referencia, origem_criacao, created_by)
               VALUES ($1,$2,$3,$4,$5)
               RETURNING id, obra_id, numero_sequencial, numero_legivel,
                         data_referencia, status, created_at, is_atrasado""",
            obra_id, numero, data_ref,
            data.get("origem_criacao", "online"), user["id"],
        )
    return dict(row)


async def get_rdo(rdo_id: UUID, user: dict) -> dict:
    row = await db.fetchone(
        """SELECT r.*,
                  o.numero_contrato, o.objeto_contratual, o.empresa_contratada
           FROM rdos r
           JOIN obras o ON o.id = r.obra_id
           WHERE r.id=$1 AND r.deleted_at IS NULL""",
        rdo_id,
    )
    if not row:
        raise HTTPException(404, "RDO não encontrado")
    return dict(row)


async def atualizar_rdo(rdo_id: UUID, data: dict, user: dict, request: Request) -> dict:
    rdo = await db.fetchone(
        "SELECT id, obra_id, status FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id
    )
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")
    if rdo["status"] != "rascunho":
        raise HTTPException(409, f"RDO em status '{rdo['status']}' não pode ser editado")

    role_na_obra = await get_role_na_obra(user, rdo["obra_id"])
    if role_na_obra not in ("fornecedor",) and user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Sem permissão para editar RDO")

    campos = {k: v for k, v in data.items() if v is not None}
    if not campos:
        return await get_rdo(rdo_id, user)

    sets = ", ".join(f"{k}=${i+2}" for i, k in enumerate(campos.keys()))
    vals = list(campos.values())

    async with db_session_com_contexto(user, request) as conn:
        row = await conn.fetchrow(
            f"""UPDATE rdos SET {sets} WHERE id=$1 AND status='rascunho'
                RETURNING id, obra_id, numero_sequencial, numero_legivel,
                          data_referencia, status, atividades_executadas,
                          efetivo, equipamentos, ocorrencias, paralisacoes,
                          nao_conformidades, comentarios, campos_extras,
                          latitude, longitude, created_at""",
            rdo_id, *vals,
        )
    if not row:
        raise HTTPException(409, "Não foi possível atualizar — RDO pode ter mudado de status")
    return dict(row)


async def autosave_rdo(rdo_id: UUID, data: dict, user: dict) -> dict:
    rdo = await db.fetchone(
        "SELECT id, obra_id, status FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id
    )
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")
    if rdo["status"] != "rascunho":
        raise HTTPException(409, "RDO não está em rascunho — auto-save bloqueado")

    versao_esperada = data.pop("autosave_versao", 0)
    campos = {k: v for k, v in data.items() if v is not None}
    if not campos:
        return {"status": "nada_a_salvar"}

    sets = ", ".join(f"{k}=${i+2}" for i, k in enumerate(campos.keys()))
    vals = list(campos.values())

    nova_versao = await db.fetchval(
        f"""UPDATE rdos SET {sets},
            last_autosave_at=now(),
            autosave_versao=autosave_versao+1
            WHERE id=$1 AND created_by=${ len(vals)+2 } AND autosave_versao=${ len(vals)+3 }
            RETURNING autosave_versao""",
        rdo_id, *vals, user["id"], versao_esperada,
    )

    if nova_versao is None:
        versao_atual = await db.fetchval("SELECT autosave_versao FROM rdos WHERE id=$1", rdo_id)
        return {"status": "conflito", "versao_esperada": versao_esperada, "versao_atual": versao_atual}

    return {"status": "salvo", "versao": nova_versao}


async def excluir_rdo(rdo_id: UUID, user: dict, request: Request):
    async with db_session_com_contexto(user, request) as conn:
        rdo = await conn.fetchrow(
            "SELECT id, obra_id, status, deleted_at FROM rdos WHERE id=$1 FOR UPDATE", rdo_id
        )
        if not rdo or rdo["deleted_at"]:
            raise HTTPException(404, "RDO não encontrado")
        if rdo["status"] in ("em_assinatura", "finalizado"):
            raise HTTPException(
                409,
                f"RDO em status '{rdo['status']}' não pode ser excluído. Reabra antes de excluir.",
            )

        role_na_obra = await get_role_na_obra(user, rdo["obra_id"])
        if role_na_obra not in ("fiscal_suape", "admin", "super_admin") and user["role"] != "super_admin":
            raise HTTPException(403, "Sem permissão para excluir RDO")

        await conn.execute(
            "UPDATE rdos SET deleted_at=now(), deleted_by=$1 WHERE id=$2", user["id"], rdo_id
        )
        await conn.execute(
            """INSERT INTO rdo_etapas
               (rdo_id, etapa, decisao, user_id, role_na_obra, actor_type, comentario)
               VALUES ($1,'exclusao','excluido',$2,$3,'user','RDO excluído (soft delete)')""",
            rdo_id, user["id"], role_na_obra or user["role"],
        )


async def listar_historico(rdo_id: UUID) -> list:
    rows = await db.fetchall(
        """SELECT e.id, e.etapa, e.decisao, e.user_id, e.role_na_obra,
                  e.actor_type, e.comentario, e.registrado_em,
                  u.nome AS user_nome
           FROM rdo_etapas e
           LEFT JOIN public.users u ON u.id = e.user_id
           WHERE e.rdo_id=$1
           ORDER BY e.registrado_em DESC""",
        rdo_id,
    )
    return [dict(r) for r in rows]


async def listar_comentarios(rdo_id: UUID) -> list:
    rows = await db.fetchall(
        """SELECT c.id, c.texto, c.tipo, c.created_at, u.nome AS autor
           FROM rdo_comentarios c
           JOIN public.users u ON u.id = c.user_id
           WHERE c.rdo_id=$1 ORDER BY c.created_at""",
        rdo_id,
    )
    return [dict(r) for r in rows]


async def criar_comentario(rdo_id: UUID, user: dict, texto: str, tipo: str, request: Request):
    async with db_session_com_contexto(user, request) as conn:
        await conn.execute(
            "INSERT INTO rdo_comentarios (rdo_id, user_id, texto, tipo) VALUES ($1,$2,$3,$4)",
            rdo_id, user["id"], texto, tipo,
        )
    return {"status": "comentario_criado"}
