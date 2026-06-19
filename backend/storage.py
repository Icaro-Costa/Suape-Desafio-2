"""
Abstração de storage de arquivos (PDFs, mídias).

Em produção, usa o Supabase Storage via REST API. Em desenvolvimento local
sem credenciais reais de Supabase (SUPABASE_URL ainda como placeholder),
cai para disco local em backend/storage_local/ — assim o fluxo completo
(aprovação → PDF → assinatura) funciona de ponta a ponta sem precisar de
conta na nuvem.
"""
import os
from pathlib import Path

import httpx

from config import settings

LOCAL_STORAGE_ROOT = Path(__file__).resolve().parent / "storage_local"


def _usa_storage_local() -> bool:
    return not settings.supabase_url or "placeholder" in settings.supabase_url


async def upload_bytes(path: str, conteudo: bytes, mime_type: str) -> None:
    if _usa_storage_local():
        destino = LOCAL_STORAGE_ROOT / path
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return

    url = f"{settings.supabase_url}/storage/v1/object/documentos/{path}"
    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": mime_type,
        "x-upsert": "true",
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, content=conteudo, headers=headers)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Falha no upload para storage: {resp.status_code} {resp.text}")


async def download_bytes(path: str) -> bytes:
    if _usa_storage_local():
        origem = LOCAL_STORAGE_ROOT / path
        if not origem.exists():
            raise FileNotFoundError(f"Arquivo não encontrado no storage local: {path}")
        return origem.read_bytes()

    url = f"{settings.supabase_url}/storage/v1/object/documentos/{path}"
    headers = {"Authorization": f"Bearer {settings.supabase_service_role_key}"}
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url, headers=headers)
    if resp.status_code != 200:
        raise RuntimeError(f"Falha ao baixar do storage: {resp.status_code} {resp.text}")
    return resp.content


async def signed_url(path: str, expires_in: int = 3600) -> str:
    """Retorna uma URL para acessar o arquivo. Em storage local, devolve um caminho file:// informativo."""
    if _usa_storage_local():
        return f"file://{LOCAL_STORAGE_ROOT / path}"

    url = f"{settings.supabase_url}/storage/v1/object/sign/documentos/{path}"
    headers = {"Authorization": f"Bearer {settings.supabase_service_role_key}"}
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(url, json={"expiresIn": expires_in}, headers=headers)
    if resp.status_code != 200:
        raise RuntimeError(f"Falha ao gerar URL assinada: {resp.status_code} {resp.text}")
    data = resp.json()
    return f"{settings.supabase_url}/storage/v1{data.get('signedURL', '')}"
