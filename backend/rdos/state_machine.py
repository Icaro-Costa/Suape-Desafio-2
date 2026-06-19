"""
Máquina de estados do RDO.
Todas as transições de status passam por aqui — nunca diretamente pelo endpoint.
"""
import json
import hashlib
from uuid import UUID
from datetime import datetime, timezone
from fastapi import HTTPException, Request

from database import db, db_session_com_contexto
from auth.dependencies import get_role_na_obra

TRANSICOES_VALIDAS = {
    "rascunho":           ["em_revisao_externo", "em_aprovacao_suape"],
    "em_revisao_externo": ["em_aprovacao_suape", "rascunho"],
    "em_aprovacao_suape": ["bloqueado", "rascunho"],
    "bloqueado":          ["em_assinatura"],
    "em_assinatura":      ["finalizado"],
    "finalizado":         ["reaberto"],
    "reaberto":           ["rascunho"],
}

TRANSICOES_ROLES = {
    ("rascunho", "em_revisao_externo"):    ["fornecedor"],
    ("rascunho", "em_aprovacao_suape"):    ["fornecedor"],
    ("em_revisao_externo", "em_aprovacao_suape"): ["fiscal_externo"],
    ("em_revisao_externo", "rascunho"):    ["fiscal_externo"],
    ("em_aprovacao_suape", "bloqueado"):   ["fiscal_suape"],
    ("em_aprovacao_suape", "rascunho"):    ["fiscal_suape"],
    ("bloqueado", "em_assinatura"):        ["sistema"],
    ("em_assinatura", "finalizado"):       ["sistema"],
    ("finalizado", "reaberto"):            ["super_admin", "admin", "fiscal_suape"],
    ("reaberto", "rascunho"):              ["sistema"],
}


def _validar_transicao(status_atual: str, novo_status: str, role: str):
    if novo_status not in TRANSICOES_VALIDAS.get(status_atual, []):
        raise HTTPException(
            409,
            f"Transição inválida: '{status_atual}' → '{novo_status}'"
        )
    roles_permitidos = TRANSICOES_ROLES.get((status_atual, novo_status), [])
    if roles_permitidos and role not in roles_permitidos + ["super_admin"]:
        raise HTTPException(403, f"Transição '{status_atual}' → '{novo_status}' requer: {roles_permitidos}")


async def enviar_para_revisao(rdo_id: UUID, user: dict, request: Request):
    """Fornecedor envia RDO: rascunho → em_revisao_externo ou em_aprovacao_suape."""
    rdo = await db.fetchone("SELECT * FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id)
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")

    role_na_obra = await get_role_na_obra(user, rdo["obra_id"])
    if role_na_obra != "fornecedor" and user["role"] not in ("super_admin", "admin"):
        raise HTTPException(403, "Apenas o fornecedor pode enviar o RDO")

    # Verifica se obra tem fiscal externo
    obra = await db.fetchone("SELECT fiscal_externo_id FROM obras WHERE id=$1", rdo["obra_id"])
    novo_status = "em_revisao_externo" if obra["fiscal_externo_id"] else "em_aprovacao_suape"

    _validar_transicao(rdo["status"], novo_status, role_na_obra or user["role"])

    async with db_session_com_contexto(user, request) as conn:
        await conn.execute(
            "UPDATE rdos SET status=$1, enviado_revisao_at=now() WHERE id=$2",
            novo_status, rdo_id,
        )
        await conn.execute(
            """INSERT INTO rdo_etapas
               (rdo_id, etapa, decisao, user_id, role_na_obra, actor_type)
               VALUES ($1,'envio_revisao','aprovado',$2,$3,'user')""",
            rdo_id, user["id"], role_na_obra or user["role"],
        )
    return {"status": novo_status}


async def aprovar_rdo(rdo_id: UUID, user: dict, request: Request, comentario: str = None):
    """
    Aprovação pelo fiscal externo (→ em_aprovacao_suape) ou
    fiscal SUAPE (→ bloqueado com snapshot).
    """
    rdo = await db.fetchone("SELECT * FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id)
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")

    role_na_obra = await get_role_na_obra(user, rdo["obra_id"])

    if rdo["status"] == "em_revisao_externo":
        _validar_transicao(rdo["status"], "em_aprovacao_suape", role_na_obra or user["role"])
        async with db_session_com_contexto(user, request) as conn:
            await conn.execute(
                "UPDATE rdos SET status='em_aprovacao_suape', aprovado_externo_at=now(), aprovado_externo_por=$1 WHERE id=$2",
                user["id"], rdo_id,
            )
            await conn.execute(
                """INSERT INTO rdo_etapas
                   (rdo_id, etapa, decisao, user_id, role_na_obra, comentario, actor_type)
                   VALUES ($1,'aprovacao_externo','aprovado',$2,$3,$4,'user')""",
                rdo_id, user["id"], role_na_obra or user["role"], comentario,
            )
        return {"status": "em_aprovacao_suape"}

    elif rdo["status"] == "em_aprovacao_suape":
        _validar_transicao(rdo["status"], "bloqueado", role_na_obra or user["role"])
        versao_id = await bloquear_rdo_apos_aprovacao(rdo_id, user, request)
        # Dispara geração de PDF (Celery)
        try:
            from workers.tasks_pdf import gerar_pdf_rdo_async
            gerar_pdf_rdo_async.delay(str(rdo_id), str(versao_id))
        except Exception:
            pass  # se Celery não estiver rodando, continua sem PDF
        return {"status": "bloqueado", "versao_id": str(versao_id)}
    else:
        raise HTTPException(409, f"RDO em status '{rdo['status']}' não pode ser aprovado")


async def reprovar_rdo(rdo_id: UUID, user: dict, request: Request, comentario: str):
    """Fiscal reprova: volta para rascunho com comentário obrigatório."""
    if not comentario or not comentario.strip():
        raise HTTPException(422, "Comentário é obrigatório na reprovação")

    rdo = await db.fetchone("SELECT * FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id)
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")

    role_na_obra = await get_role_na_obra(user, rdo["obra_id"])

    if rdo["status"] == "em_revisao_externo":
        etapa = "reprovacao_externo"
    elif rdo["status"] == "em_aprovacao_suape":
        etapa = "reprovacao_suape"
    else:
        raise HTTPException(409, f"RDO em status '{rdo['status']}' não pode ser reprovado")

    _validar_transicao(rdo["status"], "rascunho", role_na_obra or user["role"])

    async with db_session_com_contexto(user, request) as conn:
        await conn.execute("UPDATE rdos SET status='rascunho' WHERE id=$1", rdo_id)
        await conn.execute(
            """INSERT INTO rdo_etapas
               (rdo_id, etapa, decisao, user_id, role_na_obra, comentario, actor_type)
               VALUES ($1,$2,'reprovado',$3,$4,$5,'user')""",
            rdo_id, etapa, user["id"], role_na_obra or user["role"], comentario,
        )
        await conn.execute(
            """INSERT INTO rdo_comentarios (rdo_id, user_id, texto, tipo)
               VALUES ($1,$2,$3,'solicitacao_correcao')""",
            rdo_id, user["id"], comentario,
        )
    return {"status": "rascunho"}


async def reabrir_rdo(rdo_id: UUID, user: dict, request: Request, justificativa: str):
    """Reabertura excepcional: finalizado → rascunho com invalidação de versão/assinaturas."""
    if not justificativa or not justificativa.strip():
        raise HTTPException(422, "Justificativa de reabertura é obrigatória")

    async with db_session_com_contexto(user, request) as conn:
        rdo = await conn.fetchrow(
            "SELECT id, status, current_version_id, obra_id FROM rdos WHERE id=$1 FOR UPDATE",
            rdo_id,
        )
        if not rdo:
            raise HTTPException(404, "RDO não encontrado")
        if rdo["status"] != "finalizado":
            raise HTTPException(409, f"RDO em status '{rdo['status']}' — apenas 'finalizado' pode ser reaberto")

        role_na_obra = await get_role_na_obra(user, rdo["obra_id"])
        if role_na_obra not in ("super_admin", "fiscal_suape", "admin") and user["role"] not in ("super_admin",):
            raise HTTPException(403, "Sem permissão para reabrir RDO")

        versao_id = rdo["current_version_id"]

        if versao_id:
            await conn.execute(
                """UPDATE rdo_versoes SET status='invalidado', invalidado_em=now(),
                   invalidado_por=$1, motivo_invalidacao=$2 WHERE id=$3""",
                user["id"], justificativa, versao_id,
            )
            await conn.execute(
                """UPDATE rdo_assinaturas
                   SET status='invalidado', invalidado_at=now(), invalidado_por=$1, motivo_invalidacao=$2
                   WHERE rdo_versao_id=$3 AND status IN ('pendente','assinado')""",
                user["id"], justificativa, versao_id,
            )

        await conn.execute(
            """INSERT INTO rdo_etapas
               (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, comentario, actor_type)
               VALUES ($1,$2,'reabertura','concluido',$3,$4,$5,'user')""",
            rdo_id, versao_id, user["id"], role_na_obra or user["role"], justificativa,
        )

        await conn.execute("UPDATE rdos SET status='reaberto' WHERE id=$1", rdo_id)
        await conn.execute(
            """UPDATE rdos SET status='rascunho', current_version_id=NULL,
               justificativa_reabertura=$1, reaberto_at=now(), reaberto_por=$2 WHERE id=$3""",
            justificativa, user["id"], rdo_id,
        )

    return {"status": "rascunho", "mensagem": "RDO reaberto com sucesso"}


async def bloquear_rdo_apos_aprovacao(rdo_id: UUID, fiscal_suape: dict, request: Request) -> UUID:
    """
    Cria snapshot imutável + versão + bloqueia RDO em uma única transação.
    SELECT FOR UPDATE impede aprovação dupla simultânea.
    """
    async with db_session_com_contexto(fiscal_suape, request) as conn:
        rdo_row = await conn.fetchrow(
            "SELECT id, status, obra_id FROM rdos WHERE id=$1 FOR UPDATE", rdo_id
        )
        if not rdo_row:
            raise HTTPException(404, "RDO não encontrado")
        if rdo_row["status"] != "em_aprovacao_suape":
            raise HTTPException(
                409,
                f"RDO em status '{rdo_row['status']}' — esperado 'em_aprovacao_suape'.",
            )

        numero_versao = await conn.fetchval(
            "SELECT COALESCE(MAX(numero_versao),0)+1 FROM rdo_versoes WHERE rdo_id=$1", rdo_id
        )

        rdo = await conn.fetchrow("SELECT * FROM rdos WHERE id=$1", rdo_id)
        obra = await conn.fetchrow("SELECT * FROM obras WHERE id=$1", rdo_row["obra_id"])
        midias = await conn.fetch(
            """SELECT id, tipo, storage_path, arquivo_hash, arquivo_size, mime_type,
                      latitude, longitude, capturado_em FROM rdo_midias
               WHERE rdo_id=$1 AND deleted_at IS NULL""",
            rdo_id,
        )

        snapshot = {
            "versao_schema": "1.0",
            "versao_numero": numero_versao,
            "bloqueado_em":  datetime.now(timezone.utc).isoformat(),
            "bloqueado_por": str(fiscal_suape["id"]),
            "rdo": {
                "id": str(rdo["id"]),
                "obra": {
                    "numero_contrato":    obra["numero_contrato"],
                    "objeto_contratual":  obra["objeto_contratual"],
                    "empresa_contratada": obra["empresa_contratada"],
                    "fiscal_suape_id":    str(obra["fiscal_suape_id"]) if obra["fiscal_suape_id"] else None,
                },
                "data_referencia":       rdo["data_referencia"].isoformat() if rdo["data_referencia"] else None,
                "clima_automatico":      rdo["clima_automatico"],
                "latitude":              str(rdo["latitude"]) if rdo["latitude"] else None,
                "longitude":             str(rdo["longitude"]) if rdo["longitude"] else None,
                "atividades_executadas": rdo["atividades_executadas"],
                "efetivo":               rdo["efetivo"],
                "equipamentos":          rdo["equipamentos"],
                "ocorrencias":           rdo["ocorrencias"],
                "paralisacoes":          rdo["paralisacoes"],
                "nao_conformidades":     rdo["nao_conformidades"],
                "comentarios":           rdo["comentarios"],
                "campos_extras":         rdo["campos_extras"],
                "midias": [
                    {
                        "id":           str(m["id"]),
                        "tipo":         m["tipo"],
                        "storage_path": m["storage_path"],
                        "arquivo_hash": m["arquivo_hash"],
                        "arquivo_size": m["arquivo_size"],
                        "mime_type":    m["mime_type"],
                        "latitude":     str(m["latitude"]) if m["latitude"] else None,
                        "longitude":    str(m["longitude"]) if m["longitude"] else None,
                        "capturado_em": m["capturado_em"].isoformat() if m["capturado_em"] else None,
                    }
                    for m in midias
                ],
            },
        }

        snapshot_json = json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
        hash_sha256   = hashlib.sha256(snapshot_json.encode()).hexdigest()

        versao_id = await conn.fetchval(
            """INSERT INTO rdo_versoes
               (rdo_id, numero_versao, snapshot_json, snapshot_hash, bloqueado_por)
               VALUES ($1,$2,$3,$4,$5) RETURNING id""",
            rdo_id, numero_versao, snapshot_json, hash_sha256, fiscal_suape["id"],
        )

        await conn.execute(
            """UPDATE rdos SET status='bloqueado', current_version_id=$1, bloqueado_at=now(),
               aprovado_suape_at=now(), aprovado_suape_por=$2 WHERE id=$3""",
            versao_id, fiscal_suape["id"], rdo_id,
        )

        await conn.execute(
            """INSERT INTO rdo_etapas
               (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, actor_type)
               VALUES ($1,$2,'aprovacao_suape','aprovado',$3,'fiscal_suape','user')""",
            rdo_id, versao_id, fiscal_suape["id"],
        )

    return versao_id
