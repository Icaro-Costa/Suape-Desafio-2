"""
Relatórios: PDF individual por RDO, PDF consolidado por obra/período.
"""
from datetime import date
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from auth.dependencies import get_current_user
from relatorios import service

router = APIRouter()


@router.get("/rdos/{rdo_id}/pdf")
async def pdf_rdo(rdo_id: UUID, user=Depends(get_current_user)):
    pdf_bytes, filename = await service.gerar_pdf_rdo(rdo_id, user)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/obras/{obra_id}/consolidado")
async def pdf_consolidado(
    obra_id: UUID,
    data_inicio: Optional[date] = Query(None),
    data_fim: Optional[date] = Query(None),
    user=Depends(get_current_user),
):
    pdf_bytes, filename = await service.gerar_pdf_consolidado(obra_id, data_inicio, data_fim, user)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/obras/{obra_id}/indicadores")
async def indicadores_obra(obra_id: UUID, user=Depends(get_current_user)):
    return await service.indicadores_obra(obra_id, user)
