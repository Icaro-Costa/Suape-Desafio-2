from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from auth.dependencies import get_current_user
from midias import service

router = APIRouter()


@router.get("")
async def listar_midias(rdo_id: UUID, user=Depends(get_current_user)):
    return await service.listar_midias(rdo_id)


@router.post("", status_code=201)
async def upload_midia(
    rdo_id: UUID,
    request: Request,
    arquivo: UploadFile = File(...),
    descricao: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    user=Depends(get_current_user),
):
    return await service.upload_midia(rdo_id, user, request, arquivo, descricao, latitude, longitude)


@router.delete("/{midia_id}", status_code=204)
async def excluir_midia(midia_id: UUID, request: Request, user=Depends(get_current_user)):
    await service.excluir_midia(midia_id, user, request)


@router.get("/{midia_id}/download")
async def download_midia(midia_id: UUID, user=Depends(get_current_user)):
    return await service.gerar_url_download(midia_id, user)
