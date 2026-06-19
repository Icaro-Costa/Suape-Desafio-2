"""
LGPD Art. 18 — direitos do titular dos dados.
"""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from auth.dependencies import get_current_user
from lgpd import service

router = APIRouter()


class ConsentimentoSchema(BaseModel):
    finalidade: str
    consentido: bool


class SolicitacaoLGPDSchema(BaseModel):
    tipo_solicitacao: str  # exclusao | portabilidade | retificacao | oposicao
    justificativa: Optional[str] = None


@router.get("/consentimentos")
async def listar_consentimentos(user=Depends(get_current_user)):
    return await service.listar_consentimentos(user["id"])


@router.post("/consentimentos", status_code=201)
async def registrar_consentimento(body: ConsentimentoSchema, user=Depends(get_current_user)):
    await service.registrar_consentimento(user["id"], body.finalidade, body.consentido)
    return {"status": "registrado"}


@router.post("/solicitacoes", status_code=201)
async def criar_solicitacao(body: SolicitacaoLGPDSchema, user=Depends(get_current_user)):
    return await service.criar_solicitacao(user["id"], body.tipo_solicitacao, body.justificativa)


@router.get("/solicitacoes")
async def listar_solicitacoes(user=Depends(get_current_user)):
    return await service.listar_solicitacoes(user["id"])


@router.get("/solicitacoes/{solicitacao_id}")
async def get_solicitacao(solicitacao_id: UUID, user=Depends(get_current_user)):
    return await service.get_solicitacao(solicitacao_id, user["id"])
