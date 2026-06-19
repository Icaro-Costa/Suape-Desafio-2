"""
Worker Celery: envio de e-mails transacionais via Resend.
"""
import asyncio
import httpx
from workers.celery_app import celery_app
from config import settings


@celery_app.task(name="workers.tasks_email.enviar_email", bind=True, max_retries=3)
def enviar_email(self, destinatario: str, assunto: str, html: str):
    try:
        asyncio.run(_enviar(destinatario, assunto, html))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1))


async def _enviar(destinatario: str, assunto: str, html: str):
    if not settings.resend_api_key:
        return  # não configurado — ignora silenciosamente

    payload = {
        "from": settings.email_from,
        "to": [destinatario],
        "subject": assunto,
        "html": html,
    }
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            "https://api.resend.com/emails",
            json=payload,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
        )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Resend retornou {resp.status_code}: {resp.text}")


@celery_app.task(name="workers.tasks_email.notificar_rdo_enviado")
def notificar_rdo_enviado(rdo_id: str, destinatario_email: str, destinatario_nome: str, numero_rdo: str):
    html = f"""
    <p>Olá, {destinatario_nome}!</p>
    <p>O RDO <strong>{numero_rdo}</strong> foi enviado para revisão e aguarda sua análise.</p>
    <p>Acesse o sistema para visualizar e aprovar ou reprovar.</p>
    <p>SUAPE — Sistema RDO Digital</p>
    """
    enviar_email.delay(destinatario_email, f"RDO {numero_rdo} aguarda revisão", html)


@celery_app.task(name="workers.tasks_email.notificar_rdo_aprovado")
def notificar_rdo_aprovado(rdo_id: str, destinatario_email: str, destinatario_nome: str, numero_rdo: str):
    html = f"""
    <p>Olá, {destinatario_nome}!</p>
    <p>O RDO <strong>{numero_rdo}</strong> foi <strong>aprovado</strong> pelo Fiscal SUAPE.</p>
    <p>O documento está sendo preparado para coleta de assinaturas.</p>
    <p>SUAPE — Sistema RDO Digital</p>
    """
    enviar_email.delay(destinatario_email, f"RDO {numero_rdo} aprovado — em assinatura", html)


@celery_app.task(name="workers.tasks_email.notificar_rdo_reprovado")
def notificar_rdo_reprovado(rdo_id: str, destinatario_email: str, destinatario_nome: str, numero_rdo: str, motivo: str):
    html = f"""
    <p>Olá, {destinatario_nome}!</p>
    <p>O RDO <strong>{numero_rdo}</strong> foi <strong>reprovado</strong> e retornou para ajustes.</p>
    <p><strong>Motivo:</strong> {motivo}</p>
    <p>Acesse o sistema para corrigir e reenviar.</p>
    <p>SUAPE — Sistema RDO Digital</p>
    """
    enviar_email.delay(destinatario_email, f"RDO {numero_rdo} devolvido para correção", html)


@celery_app.task(name="workers.tasks_email.notificar_assinatura_pendente")
def notificar_assinatura_pendente(destinatario_email: str, destinatario_nome: str, numero_rdo: str, link_assinatura: str):
    html = f"""
    <p>Olá, {destinatario_nome}!</p>
    <p>O RDO <strong>{numero_rdo}</strong> aguarda sua assinatura digital.</p>
    <p><a href="{link_assinatura}">Clique aqui para assinar</a></p>
    <p>SUAPE — Sistema RDO Digital</p>
    """
    enviar_email.delay(destinatario_email, f"RDO {numero_rdo} aguarda sua assinatura", html)


@celery_app.task(name="workers.tasks_email.resumo_diario_pendencias")
def resumo_diario_pendencias():
    """Scheduled: dispara às 08h todo dia útil via Celery Beat."""
    asyncio.run(_resumo_pendencias())


async def _resumo_pendencias():
    import asyncpg
    from config import settings as cfg

    conn = await asyncpg.connect(cfg.database_url)
    try:
        rows = await conn.fetch(
            """SELECT u.email, u.nome, COUNT(r.id) AS pendencias
               FROM public.users u
               JOIN user_obra_permissao uop ON uop.user_id = u.id AND uop.revoked_at IS NULL
               JOIN rdos r ON r.obra_id = uop.obra_id
               WHERE r.deleted_at IS NULL
                 AND (
                   (r.status = 'em_revisao_externo' AND uop.role = 'fiscal_externo') OR
                   (r.status = 'em_aprovacao_suape' AND uop.role = 'fiscal_suape')
                 )
               GROUP BY u.id, u.email, u.nome
               HAVING COUNT(r.id) > 0"""
        )
    finally:
        await conn.close()

    for row in rows:
        n = row["pendencias"]
        html = f"""
        <p>Olá, {row['nome']}!</p>
        <p>Você tem <strong>{n} RDO(s)</strong> aguardando sua análise hoje.</p>
        <p>Acesse o sistema para revisar.</p>
        <p>SUAPE — Sistema RDO Digital</p>
        """
        await _enviar(row["email"], f"[SUAPE RDO] {n} pendência(s) aguardando", html)
