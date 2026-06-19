from uuid import UUID
from fastapi import APIRouter, Depends, Header, Request
from typing import Optional

from auth.dependencies import get_current_user
from assinaturas import service

router = APIRouter()


@router.post("/rdos/{rdo_id}/iniciar", status_code=200)
async def iniciar_coleta(rdo_id: UUID, request: Request, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin", "fiscal_suape"):
        from fastapi import HTTPException
        raise HTTPException(403, "Apenas fiscal_suape pode iniciar coleta de assinaturas")
    return await service.iniciar_coleta_assinatura(rdo_id, user, request)


@router.post("/webhook/d4sign")
async def webhook_d4sign(
    request: Request,
    x_d4sign_signature: Optional[str] = Header(None),
):
    raw_body = await request.body()
    try:
        payload = await request.json()
    except Exception:
        from fastapi import HTTPException
        raise HTTPException(400, "Payload JSON inválido")

    return await service.processar_webhook_d4sign(payload, raw_body, x_d4sign_signature, request)
