from uuid import UUID
from typing import Optional
from fastapi import HTTPException
from database import db


async def listar_consentimentos(user_id: UUID) -> list:
    rows = await db.fetchall(
        "SELECT id, finalidade, consentido, created_at, revogado_at FROM lgpd_consentimentos WHERE user_id=$1 ORDER BY created_at DESC",
        user_id,
    )
    return [dict(r) for r in rows]


async def registrar_consentimento(user_id: UUID, finalidade: str, consentido: bool):
    await db.execute(
        """INSERT INTO lgpd_consentimentos (user_id, finalidade, consentido)
           VALUES ($1,$2,$3)""",
        user_id, finalidade, consentido,
    )


async def criar_solicitacao(user_id: UUID, tipo: str, justificativa: Optional[str]) -> dict:
    tipos_validos = ("exclusao", "portabilidade", "retificacao", "oposicao")
    if tipo not in tipos_validos:
        raise HTTPException(422, f"tipo_solicitacao inválido. Use: {tipos_validos}")

    pendente = await db.fetchone(
        "SELECT id FROM lgpd_solicitacoes WHERE user_id=$1 AND tipo_solicitacao=$2 AND status='pendente'",
        user_id, tipo,
    )
    if pendente:
        raise HTTPException(409, f"Já existe solicitação de '{tipo}' pendente")

    row = await db.fetchone(
        """INSERT INTO lgpd_solicitacoes (user_id, tipo_solicitacao, justificativa)
           VALUES ($1,$2,$3)
           RETURNING id, tipo_solicitacao, status, prazo_resposta, created_at""",
        user_id, tipo, justificativa,
    )

    # Dispara worker assíncrono
    try:
        from workers.tasks_lgpd import processar_solicitacao_lgpd
        processar_solicitacao_lgpd.apply_async(args=[str(row["id"])], countdown=5)
    except Exception:
        pass  # Celery offline — será processado quando voltar

    return dict(row)


async def listar_solicitacoes(user_id: UUID) -> list:
    rows = await db.fetchall(
        "SELECT id, tipo_solicitacao, status, justificativa, prazo_resposta, concluido_em, created_at FROM lgpd_solicitacoes WHERE user_id=$1 ORDER BY created_at DESC",
        user_id,
    )
    return [dict(r) for r in rows]


async def get_solicitacao(solicitacao_id: UUID, user_id: UUID) -> dict:
    row = await db.fetchone(
        "SELECT * FROM lgpd_solicitacoes WHERE id=$1 AND user_id=$2",
        solicitacao_id, user_id,
    )
    if not row:
        raise HTTPException(404, "Solicitação não encontrada")
    return dict(row)
