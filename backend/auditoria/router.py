"""
Módulo de auditoria: consulta de logs, exportação CSV/JSON, análise IA.
"""
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from auth.dependencies import get_current_user
from auditoria import service

router = APIRouter()


@router.get("")
async def listar_audit_log(
    tabela: Optional[str] = None,
    operacao: Optional[str] = None,
    user_id: Optional[UUID] = None,
    obra_id: Optional[UUID] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(50, ge=1, le=200),
    user=Depends(get_current_user),
):
    if user["role"] not in ("super_admin", "admin", "auditor", "fiscal_suape"):
        raise HTTPException(403, "Acesso restrito à auditoria")
    return await service.listar_logs(
        tabela=tabela,
        operacao=operacao,
        user_id=user_id,
        obra_id=obra_id,
        data_inicio=data_inicio,
        data_fim=data_fim,
        pagina=pagina,
        por_pagina=por_pagina,
    )


@router.get("/resumo")
async def resumo_audit(
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    user=Depends(get_current_user),
):
    if user["role"] not in ("super_admin", "admin", "auditor", "fiscal_suape"):
        raise HTTPException(403, "Acesso restrito à auditoria")
    return await service.resumo(data_inicio, data_fim)


@router.get("/exportar")
async def exportar_audit(
    formato: str = Query("json", pattern="^(json|csv)$"),
    tabela: Optional[str] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    user=Depends(get_current_user),
):
    if user["role"] not in ("super_admin", "admin", "auditor", "fiscal_suape"):
        raise HTTPException(403, "Acesso restrito")
    dados, content_type, filename = await service.exportar(formato, tabela, data_inicio, data_fim)
    return Response(content=dados, media_type=content_type, headers={
        "Content-Disposition": f"attachment; filename={filename}"
    })


@router.post("/ia/analisar")
async def analisar_ia(
    obra_id: Optional[UUID] = None,
    pergunta: str = Query(...),
    user=Depends(get_current_user),
):
    if user["role"] not in ("super_admin", "admin", "fiscal_suape"):
        raise HTTPException(403, "Acesso restrito")
    return await service.analisar_com_ia(pergunta, obra_id)


@router.get("/{log_id}")
async def detalhe_audit(log_id: UUID, user=Depends(get_current_user)):
    if user["role"] not in ("super_admin", "admin", "auditor", "fiscal_suape"):
        raise HTTPException(403, "Acesso restrito à auditoria")
    return await service.get_log_detalhe(log_id)
