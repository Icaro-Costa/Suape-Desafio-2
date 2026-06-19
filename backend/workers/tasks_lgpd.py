"""
Worker Celery: execução de solicitações LGPD (Art. 18 — exclusão/portabilidade).
"""
import asyncio
import json
from datetime import datetime, timezone

from workers.celery_app import celery_app


@celery_app.task(name="workers.tasks_lgpd.processar_solicitacao_lgpd", bind=True, max_retries=2)
def processar_solicitacao_lgpd(self, solicitacao_id: str):
    try:
        asyncio.run(_processar(solicitacao_id))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


async def _processar(solicitacao_id: str):
    import asyncpg
    from config import settings

    conn = await asyncpg.connect(settings.database_url)
    try:
        sol = await conn.fetchrow(
            "SELECT * FROM lgpd_solicitacoes WHERE id=$1", solicitacao_id
        )
        if not sol or sol["status"] != "pendente":
            return

        tipo = sol["tipo_solicitacao"]

        if tipo == "exclusao":
            await _anonimizar_usuario(conn, sol["user_id"], solicitacao_id)
        elif tipo == "portabilidade":
            dados = await _exportar_dados(conn, sol["user_id"])
            await conn.execute(
                "UPDATE lgpd_solicitacoes SET dados_exportados=$1, status='concluido', concluido_em=now() WHERE id=$2",
                json.dumps(dados, ensure_ascii=False, default=str), solicitacao_id,
            )
            return

        await conn.execute(
            "UPDATE lgpd_solicitacoes SET status='concluido', concluido_em=now() WHERE id=$1",
            solicitacao_id,
        )
    finally:
        await conn.close()


async def _anonimizar_usuario(conn, user_id: str, solicitacao_id: str):
    """
    Anonimização LGPD: remove PII preservando integridade referencial.
    Usuário permanece no banco (soft-anonymize) para FK consistency.
    """
    sufixo = user_id[:8]
    await conn.execute(
        """UPDATE public.users SET
           nome='[ANONIMIZADO]',
           email=$1,
           cpf=NULL,
           mfa_secret=NULL,
           password_hash='[REMOVIDO]',
           deleted_at=now(),
           deleted_by=$2
           WHERE id=$3""",
        f"anonimizado_{sufixo}@lgpd.invalid",
        "sistema_lgpd",
        user_id,
    )
    # Remove consentimentos e tokens
    await conn.execute("DELETE FROM lgpd_consentimentos WHERE user_id=$1", user_id)
    await conn.execute("DELETE FROM refresh_tokens WHERE user_id=$1", user_id)
    await conn.execute("DELETE FROM dispositivos_push WHERE user_id=$1", user_id)


async def _exportar_dados(conn, user_id: str) -> dict:
    user = await conn.fetchrow(
        "SELECT id, nome, email, role, created_at FROM public.users WHERE id=$1", user_id
    )
    permissoes = await conn.fetch(
        """SELECT o.numero_contrato, uop.role, uop.granted_at
           FROM user_obra_permissao uop
           JOIN obras o ON o.id = uop.obra_id
           WHERE uop.user_id=$1""",
        user_id,
    )
    rdos = await conn.fetch(
        "SELECT id, obra_id, data_referencia, status, created_at FROM rdos WHERE created_by=$1",
        user_id,
    )
    return {
        "exportado_em": datetime.now(timezone.utc).isoformat(),
        "usuario": dict(user) if user else {},
        "permissoes_obras": [dict(p) for p in permissoes],
        "rdos_criados": [dict(r) for r in rdos],
    }


@celery_app.task(name="workers.tasks_lgpd.aplicar_retencao_dados")
def aplicar_retencao_dados():
    """Scheduled: purga dados expirados pela política de retenção (LGPD art. 16)."""
    asyncio.run(_aplicar_retencao())


async def _aplicar_retencao():
    import asyncpg
    from config import settings

    conn = await asyncpg.connect(settings.database_url)
    try:
        config = await conn.fetchrow(
            "SELECT prazo_dias FROM lgpd_retencao_config WHERE entidade='audit_log' LIMIT 1"
        )
        if not config:
            return

        prazo = config["prazo_dias"]
        resultado = await conn.execute(
            "DELETE FROM audit_log WHERE created_at < now() - ($1 || ' days')::interval",
            str(prazo),
        )
        # Registra no próprio audit_log que ocorreu purga
        await conn.execute(
            """INSERT INTO audit_log (tabela, operacao, new_data)
               VALUES ('audit_log','DELETE',$1)""",
            json.dumps({"motivo": "retencao_lgpd", "prazo_dias": prazo, "resultado": resultado}),
        )
    finally:
        await conn.close()
