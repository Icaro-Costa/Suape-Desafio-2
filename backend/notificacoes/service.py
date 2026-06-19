"""
Notificações push via Firebase Cloud Messaging (FCM v1 API).
"""
import json
from uuid import UUID
from fastapi import HTTPException
from database import db
from config import settings


async def registrar_dispositivo(user_id: UUID, token: str, plataforma: str, dispositivo_id: str):
    await db.execute(
        """INSERT INTO dispositivos_push (user_id, token_fcm, plataforma, dispositivo_id, ativo)
           VALUES ($1,$2,$3,$4,true)
           ON CONFLICT (dispositivo_id)
           DO UPDATE SET token_fcm=$2, ativo=true, updated_at=now()""",
        user_id, token, plataforma, dispositivo_id,
    )


async def remover_dispositivo(user_id: UUID, dispositivo_id: str):
    await db.execute(
        "UPDATE dispositivos_push SET ativo=false WHERE user_id=$1 AND dispositivo_id=$2",
        user_id, dispositivo_id,
    )


async def listar_notificacoes(user_id: UUID, apenas_nao_lidas: bool = False) -> list:
    filtro = "AND lida_em IS NULL" if apenas_nao_lidas else ""
    rows = await db.fetchall(
        f"""SELECT id, titulo, corpo, tipo, referencia_id, lida_em, created_at
            FROM notificacoes_log
            WHERE user_id=$1 {filtro}
            ORDER BY created_at DESC LIMIT 50""",
        user_id,
    )
    return [dict(r) for r in rows]


async def marcar_lida(notificacao_id: UUID, user_id: UUID):
    await db.execute(
        "UPDATE notificacoes_log SET lida_em=now() WHERE id=$1 AND user_id=$2",
        notificacao_id, user_id,
    )


async def enviar_push(user_id: UUID, titulo: str, corpo: str, tipo: str = "geral", referencia_id: str = None):
    """Envia push para todos os dispositivos ativos do usuário."""
    if not settings.firebase_credentials_json:
        return  # FCM não configurado — ignora

    tokens = await db.fetchall(
        "SELECT token_fcm FROM dispositivos_push WHERE user_id=$1 AND ativo=true",
        user_id,
    )
    if not tokens:
        return

    # Registra no log independente do push
    await db.execute(
        """INSERT INTO notificacoes_log (user_id, titulo, corpo, tipo, referencia_id)
           VALUES ($1,$2,$3,$4,$5)""",
        user_id, titulo, corpo, tipo, referencia_id,
    )

    try:
        from google.oauth2 import service_account
        import httpx

        creds_info = json.loads(settings.firebase_credentials_json)
        scopes = ["https://www.googleapis.com/auth/firebase.messaging"]
        creds = service_account.Credentials.from_service_account_info(creds_info, scopes=scopes)
        creds.refresh(httpx.Request())
        project_id = creds_info.get("project_id")

        async with httpx.AsyncClient(timeout=15) as client:
            for row in tokens:
                payload = {
                    "message": {
                        "token": row["token_fcm"],
                        "notification": {"title": titulo, "body": corpo},
                        "data": {"tipo": tipo, "referencia_id": referencia_id or ""},
                    }
                }
                await client.post(
                    f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send",
                    json=payload,
                    headers={"Authorization": f"Bearer {creds.token}"},
                )
    except Exception:
        pass  # Push é best-effort — não bloqueia fluxo principal


async def contar_pendencias(user_id: UUID) -> dict:
    row = await db.fetchone(
        """SELECT
             COUNT(*) FILTER (WHERE lida_em IS NULL) AS nao_lidas,
             COUNT(*) AS total
           FROM notificacoes_log WHERE user_id=$1""",
        user_id,
    )
    return dict(row) if row else {"nao_lidas": 0, "total": 0}
