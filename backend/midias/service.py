"""
Upload de mídias (foto/vídeo) vinculadas a RDO.
Fluxo: multipart upload → validação tipo/tamanho → EXIF → hash → Supabase Storage → DB.
"""
import hashlib
import io
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, UploadFile

from config import settings
from database import db, db_session_com_contexto

MIME_PERMITIDOS = {
    "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif",
    "video/mp4", "video/quicktime", "video/x-msvideo",
}
TAMANHO_MAX_BYTES = 100 * 1024 * 1024  # 100 MB


def _extrair_exif_gps(conteudo: bytes, mime_type: str) -> tuple:
    """Retorna (lat, lon, capturado_em) extraídos do EXIF. Falhas são silenciosas."""
    if not mime_type.startswith("image/"):
        return None, None, None
    try:
        from PIL import Image, ExifTags
        from datetime import datetime

        img = Image.open(io.BytesIO(conteudo))
        exif_data = img._getexif()
        if not exif_data:
            return None, None, None

        exif = {ExifTags.TAGS.get(k, k): v for k, v in exif_data.items()}

        lat, lon = None, None
        gps_info = exif.get("GPSInfo")
        if gps_info:
            gps = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_info.items()}

            def _to_decimal(val, ref):
                try:
                    d, m, s = val
                    dec = float(d) + float(m) / 60 + float(s) / 3600
                    if ref in ("S", "W"):
                        dec = -dec
                    return round(dec, 7)
                except Exception:
                    return None

            lat = _to_decimal(gps.get("GPSLatitude"), gps.get("GPSLatitudeRef", "N"))
            lon = _to_decimal(gps.get("GPSLongitude"), gps.get("GPSLongitudeRef", "E"))

        capturado_em = None
        dt_str = exif.get("DateTimeOriginal") or exif.get("DateTime")
        if dt_str:
            try:
                capturado_em = datetime.strptime(dt_str, "%Y:%m:%d %H:%M:%S")
            except ValueError:
                pass

        return lat, lon, capturado_em
    except Exception:
        return None, None, None


async def _supabase_upload(path: str, conteudo: bytes, mime_type: str):
    """Upload para Supabase Storage via httpx."""
    import httpx

    url = f"{settings.supabase_url}/storage/v1/object/documentos/{path}"
    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": mime_type,
        "x-upsert": "false",
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, content=conteudo, headers=headers)
    if resp.status_code not in (200, 201):
        raise HTTPException(502, f"Erro ao fazer upload para storage: {resp.text}")


async def listar_midias(rdo_id: UUID) -> list:
    rows = await db.fetchall(
        """SELECT id, tipo, storage_path, mime_type, arquivo_size, arquivo_hash,
                  latitude, longitude, capturado_em, descricao, deleted_at
           FROM rdo_midias WHERE rdo_id=$1 ORDER BY capturado_em""",
        rdo_id,
    )
    return [dict(r) for r in rows]


async def upload_midia(
    rdo_id: UUID,
    user: dict,
    request,
    arquivo: UploadFile,
    descricao: Optional[str],
    lat_manual: Optional[float],
    lon_manual: Optional[float],
):
    # Validações básicas
    mime_type = arquivo.content_type or "application/octet-stream"
    if mime_type not in MIME_PERMITIDOS:
        raise HTTPException(415, f"Tipo '{mime_type}' não permitido")

    conteudo = await arquivo.read()
    if len(conteudo) > TAMANHO_MAX_BYTES:
        raise HTTPException(413, "Arquivo excede 100 MB")
    if len(conteudo) == 0:
        raise HTTPException(400, "Arquivo vazio")

    # Verifica RDO existe e está em status editável
    rdo = await db.fetchone(
        "SELECT id, obra_id, status FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id
    )
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")
    if rdo["status"] != "rascunho":
        raise HTTPException(409, f"RDO em status '{rdo['status']}' — mídias só podem ser adicionadas em rascunho")

    # Hash SHA-256 para deduplicação e integridade
    hash_sha256 = hashlib.sha256(conteudo).hexdigest()

    # Extrai GPS/EXIF
    lat_exif, lon_exif, capturado_em = _extrair_exif_gps(conteudo, mime_type)
    lat = lat_manual if lat_manual is not None else lat_exif
    lon = lon_manual if lon_manual is not None else lon_exif

    # Caminho no storage: documentos/obras/{obra_id}/rdos/{rdo_id}/{hash}.ext
    ext = arquivo.filename.rsplit(".", 1)[-1].lower() if arquivo.filename and "." in arquivo.filename else "bin"
    storage_path = f"obras/{rdo['obra_id']}/rdos/{rdo_id}/{hash_sha256[:16]}_{arquivo.filename or 'arquivo'}"

    tipo = "video" if mime_type.startswith("video/") else "foto"

    # Upload no Supabase Storage
    await _supabase_upload(storage_path, conteudo, mime_type)

    # Persiste no banco
    async with db_session_com_contexto(user, request) as conn:
        row = await conn.fetchrow(
            """INSERT INTO rdo_midias
               (rdo_id, tipo, storage_path, arquivo_hash, arquivo_size, mime_type,
                latitude, longitude, capturado_em, descricao, created_by)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
               RETURNING id, tipo, storage_path, mime_type, arquivo_size,
                         latitude, longitude, capturado_em, descricao""",
            rdo_id, tipo, storage_path, hash_sha256, len(conteudo), mime_type,
            lat, lon, capturado_em, descricao, user["id"],
        )
    return dict(row)


async def excluir_midia(midia_id: UUID, user: dict, request):
    midia = await db.fetchone(
        """SELECT m.id, m.rdo_id, m.deleted_at, r.status AS rdo_status, r.obra_id
           FROM rdo_midias m JOIN rdos r ON r.id = m.rdo_id
           WHERE m.id=$1""",
        midia_id,
    )
    if not midia or midia["deleted_at"]:
        raise HTTPException(404, "Mídia não encontrada")
    if midia["rdo_status"] != "rascunho":
        raise HTTPException(409, f"RDO em status '{midia['rdo_status']}' — não é possível remover mídias")

    async with db_session_com_contexto(user, request) as conn:
        await conn.execute(
            "UPDATE rdo_midias SET deleted_at=now(), deleted_by=$1 WHERE id=$2",
            user["id"], midia_id,
        )


async def gerar_url_download(midia_id: UUID, user: dict) -> dict:
    """Gera URL assinada (60 min) para download seguro via Supabase Storage."""
    import httpx

    midia = await db.fetchone(
        "SELECT storage_path, deleted_at FROM rdo_midias WHERE id=$1", midia_id
    )
    if not midia or midia["deleted_at"]:
        raise HTTPException(404, "Mídia não encontrada")

    url = f"{settings.supabase_url}/storage/v1/object/sign/documentos/{midia['storage_path']}"
    headers = {"Authorization": f"Bearer {settings.supabase_service_role_key}"}
    payload = {"expiresIn": 3600}

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(url, json=payload, headers=headers)

    if resp.status_code != 200:
        raise HTTPException(502, "Erro ao gerar URL de download")

    data = resp.json()
    signed_url = f"{settings.supabase_url}/storage/v1{data.get('signedURL', '')}"
    return {"url": signed_url, "expires_in": 3600}
