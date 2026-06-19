"""
IA e integrações: chat sobre RDOs, clima OpenWeather, alertas.
"""
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from auth.dependencies import get_current_user
from ia import service

router = APIRouter()


class ChatSchema(BaseModel):
    mensagem: str
    obra_id: Optional[UUID] = None
    rdo_id: Optional[UUID] = None


@router.post("/chat")
async def chat_ia(body: ChatSchema, user=Depends(get_current_user)):
    return await service.chat(body.mensagem, body.obra_id, body.rdo_id, user)


@router.get("/clima")
async def clima_atual(lat: float = Query(...), lon: float = Query(...), user=Depends(get_current_user)):
    return await service.get_clima(lat, lon)


@router.get("/obras/{obra_id}/alertas")
async def alertas_obra(obra_id: UUID, user=Depends(get_current_user)):
    return await service.gerar_alertas(obra_id, user)


@router.get("/dashboard")
async def dashboard(user=Depends(get_current_user)):
    return await service.get_dashboard(user)
