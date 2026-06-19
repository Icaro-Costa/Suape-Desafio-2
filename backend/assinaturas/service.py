"""
Orquestração de assinaturas digitais via D4Sign.
Fluxo: bloqueado → [iniciar_coleta] → em_assinatura → webhook → finalizado
"""
import hashlib
import hmac
import json
from uuid import UUID

from fastapi import HTTPException, Request

from config import settings
from database import db, db_pool_svc, db_session_com_contexto


async def iniciar_coleta_assinatura(rdo_id: UUID, user: dict, request: Request) -> dict:
    """
    Pega o PDF já gerado, faz upload no D4Sign, cria signatários e envia.
    Só aceita RDOs em status 'bloqueado' com PDF gerado.
    """
    from assinaturas.d4sign_client import d4sign
    import httpx

    rdo = await db.fetchone(
        """SELECT r.*, rv.pdf_base_path, rv.pdf_base_hash, rv.id AS versao_id
           FROM rdos r
           JOIN rdo_versoes rv ON rv.id = r.current_version_id
           WHERE r.id=$1 AND r.deleted_at IS NULL""",
        rdo_id,
    )
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")
    if rdo["status"] != "bloqueado":
        raise HTTPException(409, f"RDO em status '{rdo['status']}' — esperado 'bloqueado'")
    if not rdo["pdf_base_path"]:
        raise HTTPException(409, "PDF ainda não foi gerado. Aguarde o processamento ou gere manualmente.")

    # Busca os signatários (fiscal_suape + fornecedor da obra)
    signatarios_db = await db.fetchall(
        """SELECT u.email, u.nome, uop.role
           FROM user_obra_permissao uop
           JOIN public.users u ON u.id = uop.user_id
           WHERE uop.obra_id=$1
             AND uop.role IN ('fiscal_suape','fornecedor')
             AND uop.revoked_at IS NULL""",
        rdo["obra_id"],
    )
    if not signatarios_db:
        raise HTTPException(422, "Obra sem fiscal_suape ou fornecedor vinculado")

    # Baixa o PDF do Supabase Storage
    dl_url = f"{settings.supabase_url}/storage/v1/object/documentos/{rdo['pdf_base_path']}"
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(
            dl_url,
            headers={"Authorization": f"Bearer {settings.supabase_service_role_key}"},
        )
    if resp.status_code != 200:
        raise HTTPException(502, "Erro ao baixar PDF para envio ao D4Sign")

    pdf_bytes = resp.content
    nome_arquivo = f"RDO_{rdo['numero_legivel'] or rdo_id}.pdf"

    # Usa o primeiro cofre configurado — para produção, criar por obra
    safe_id = settings.d4sign_token  # Em prod, buscar safe_id da obra

    upload = await d4sign.upload_documento(pdf_bytes, nome_arquivo, safe_id)
    doc_uuid = upload.get("uuid")
    if not doc_uuid:
        raise HTTPException(502, f"D4Sign não retornou uuid: {upload}")

    signatarios_payload = [
        {"email": s["email"], "act": "1", "foreign": "0", "certificadoicpbr": "0"}
        for s in signatarios_db
    ]
    await d4sign.criar_documento_signatarios(doc_uuid, signatarios_payload)
    await d4sign.enviar_para_assinar(doc_uuid, f"RDO {rdo['numero_legivel']} aguarda sua assinatura.")

    async with db_session_com_contexto(user, request) as conn:
        # Transição para em_assinatura
        await conn.execute(
            "UPDATE rdos SET status='em_assinatura', d4sign_doc_uuid=$1 WHERE id=$2",
            doc_uuid, rdo_id,
        )
        for s in signatarios_db:
            signatario = await conn.fetchrow(
                "SELECT id FROM public.users WHERE email=$1", s["email"]
            )
            if signatario:
                await conn.execute(
                    """INSERT INTO rdo_assinaturas
                       (rdo_versao_id, user_id, status, d4sign_documento_id)
                       VALUES ($1,$2,'pendente',$3)
                       ON CONFLICT DO NOTHING""",
                    rdo["versao_id"], signatario["id"], doc_uuid,
                )
        await conn.execute(
            """INSERT INTO rdo_etapas
               (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, actor_type)
               VALUES ($1,$2,'bloqueio','pendente',$3,'fiscal_suape','user')""",
            rdo_id, rdo["versao_id"], user["id"],
        )

    return {"status": "em_assinatura", "d4sign_doc_uuid": doc_uuid}


async def processar_webhook_d4sign(payload: dict, raw_body: bytes, assinatura_header: str, request: Request):
    """
    Processa callback D4Sign.
    type_post: 1=finalizado, 2=email_failed, 3=cancelado, 4=assinatura_individual
    HMAC-SHA256(uuid) com d4sign_webhook_secret.
    """
    # Validação HMAC
    if settings.d4sign_webhook_secret:
        doc_uuid = payload.get("uuid", "")
        esperado = hmac.new(
            settings.d4sign_webhook_secret.encode(),
            doc_uuid.encode(),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(esperado, assinatura_header or ""):
            raise HTTPException(401, "HMAC inválido")

    doc_uuid = payload.get("uuid")
    type_post = int(payload.get("type_post", 0))
    event_id = payload.get("id_document") or doc_uuid

    # Idempotência
    existe = await db.fetchone(
        "SELECT id FROM signature_webhook_events WHERE provider='d4sign' AND event_id=$1",
        str(event_id),
    )
    if existe:
        return {"status": "duplicado"}

    await db.execute(
        """INSERT INTO signature_webhook_events
           (provider, event_id, type_post, payload_raw)
           VALUES ('d4sign',$1,$2,$3)""",
        str(event_id), type_post, json.dumps(payload),
    )

    rdo = await db.fetchone(
        "SELECT id, status, current_version_id FROM rdos WHERE d4sign_doc_uuid=$1", doc_uuid
    )
    if not rdo:
        return {"status": "rdo_nao_encontrado"}

    if type_post == 4:
        # Assinatura individual
        email_signatario = payload.get("email")
        await _registrar_assinatura_individual(rdo, email_signatario, doc_uuid)

    elif type_post == 1:
        # Todos assinaram → finalizar
        await _finalizar_rdo(rdo, doc_uuid)

    elif type_post == 3:
        # Cancelado no D4Sign
        await db.execute(
            """UPDATE rdo_assinaturas SET status='cancelado'
               WHERE rdo_versao_id=$1 AND status='pendente'""",
            rdo["current_version_id"],
        )

    await db.execute(
        "UPDATE signature_webhook_events SET processed_at=now() WHERE provider='d4sign' AND event_id=$1",
        str(event_id),
    )
    return {"status": "processado"}


async def _registrar_assinatura_individual(rdo: dict, email: str, doc_uuid: str):
    if not email:
        return
    user = await db.fetchone("SELECT id FROM public.users WHERE email=$1", email)
    if not user:
        return
    await db.execute(
        """UPDATE rdo_assinaturas
           SET status='assinado', assinado_at=now()
           WHERE rdo_versao_id=$1 AND user_id=$2 AND status='pendente'""",
        rdo["current_version_id"], user["id"],
    )
    await db.execute(
        """INSERT INTO rdo_etapas
           (rdo_id, rdo_versao_id, etapa, decisao, user_id, actor_type)
           VALUES ($1,$2,'assinatura_coletada','aprovado',$3,'system')""",
        rdo["id"], rdo["current_version_id"], user["id"],
    )


async def _finalizar_rdo(rdo: dict, doc_uuid: str):
    from assinaturas.d4sign_client import d4sign
    import httpx

    # Baixa PDF assinado e armazena no Supabase
    try:
        pdf_assinado = await d4sign.baixar_pdf_assinado(doc_uuid)
        path_assinado = f"rdos_assinados/{rdo['id']}/{doc_uuid[:8]}_assinado.pdf"

        upload_url = f"{settings.supabase_url}/storage/v1/object/documentos/{path_assinado}"
        async with httpx.AsyncClient(timeout=60) as client:
            await client.post(
                upload_url,
                content=pdf_assinado,
                headers={
                    "Authorization": f"Bearer {settings.supabase_service_role_key}",
                    "Content-Type": "application/pdf",
                    "x-upsert": "true",
                },
            )

        await db.execute(
            "UPDATE rdo_versoes SET pdf_assinado_path=$1 WHERE id=$2",
            path_assinado, rdo["current_version_id"],
        )
    except Exception:
        pass  # PDF assinado é desejável mas não bloqueia finalização

    await db.execute(
        """UPDATE rdos SET status='finalizado', finalizado_at=now() WHERE id=$1""",
        rdo["id"],
    )
    await db.execute(
        """UPDATE rdo_versoes SET status='finalizado', finalizado_em=now() WHERE id=$1""",
        rdo["current_version_id"],
    )
    await db.execute(
        """UPDATE rdo_assinaturas SET status='assinado', assinado_at=now()
           WHERE rdo_versao_id=$1 AND status='pendente'""",
        rdo["current_version_id"],
    )
    await db.execute(
        """INSERT INTO rdo_etapas
           (rdo_id, rdo_versao_id, etapa, decisao, actor_type)
           VALUES ($1,$2,'finalizacao','concluido','system')""",
        rdo["id"], rdo["current_version_id"],
    )
