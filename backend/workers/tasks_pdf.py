"""
Worker Celery: geração de PDF do RDO via WeasyPrint e upload para Supabase Storage.
"""
import asyncio
import hashlib
import json
from datetime import datetime, timezone

from workers.celery_app import celery_app


@celery_app.task(name="workers.tasks_pdf.gerar_pdf_rdo_async", bind=True, max_retries=3)
def gerar_pdf_rdo_async(self, rdo_id: str, versao_id: str):
    try:
        asyncio.run(_gerar_pdf(rdo_id, versao_id))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))


async def _gerar_pdf(rdo_id: str, versao_id: str):
    import httpx
    from config import settings
    from database import init_db, db, db_pool_svc

    await init_db()

    versao = await db.fetchone(
        "SELECT * FROM rdo_versoes WHERE id=$1", versao_id
    )
    if not versao:
        return  # versão pode ter sido invalidada

    snapshot = json.loads(versao["snapshot_json"])
    rdo_data = snapshot.get("rdo", {})

    html = _renderizar_html(snapshot, rdo_data)

    # Gera PDF via WeasyPrint
    from weasyprint import HTML as WP_HTML
    pdf_bytes = WP_HTML(string=html, base_url=settings.app_url).write_pdf()

    pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()
    path = f"obras/{rdo_data['obra']['numero_contrato'].replace('/', '-')}/rdos/{rdo_id}/rdo_{versao_id[:8]}.pdf"

    # Upload para Supabase Storage
    upload_url = f"{settings.supabase_url}/storage/v1/object/documentos/{path}"
    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/pdf",
        "x-upsert": "true",
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(upload_url, content=pdf_bytes, headers=headers)

    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Upload falhou: {resp.text}")

    import asyncpg
    from config import settings as cfg
    conn = await asyncpg.connect(cfg.database_url)
    try:
        await conn.execute(
            """UPDATE rdo_versoes
               SET pdf_base_path=$1, pdf_base_hash=$2, pdf_gerado_em=now()
               WHERE id=$3""",
            path, pdf_hash, versao_id,
        )
    finally:
        await conn.close()


def _renderizar_html(snapshot: dict, rdo: dict) -> str:
    obra = rdo.get("obra", {})
    data_ref = rdo.get("data_referencia", "—")
    gerado_em = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")

    midias_html = ""
    for m in rdo.get("midias", []):
        if m.get("mime_type", "").startswith("image/"):
            midias_html += f'<li>{m.get("storage_path", "—")} ({m.get("arquivo_hash","")[:8]}…)</li>'

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<style>
  body {{ font-family: Arial, sans-serif; font-size: 11pt; margin: 2cm; }}
  h1 {{ font-size: 14pt; text-align: center; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0; }}
  td, th {{ border: 1px solid #aaa; padding: 4px 8px; }}
  th {{ background: #e0e0e0; }}
  .rodape {{ font-size: 8pt; color: #666; margin-top: 2cm; border-top: 1px solid #ccc; padding-top: 4px; }}
</style>
</head>
<body>
<h1>Relatório Diário de Obra — RDO</h1>
<table>
  <tr><th>Contrato</th><td>{obra.get('numero_contrato','—')}</td>
      <th>Data</th><td>{data_ref}</td></tr>
  <tr><th>Objeto</th><td colspan="3">{obra.get('objeto_contratual','—')}</td></tr>
  <tr><th>Empresa</th><td colspan="3">{obra.get('empresa_contratada','—')}</td></tr>
</table>

<h2>Atividades Executadas</h2>
<p>{rdo.get('atividades_executadas') or '—'}</p>

<h2>Efetivo</h2>
<pre>{json.dumps(rdo.get('efetivo') or {}, ensure_ascii=False, indent=2)}</pre>

<h2>Equipamentos</h2>
<pre>{json.dumps(rdo.get('equipamentos') or {}, ensure_ascii=False, indent=2)}</pre>

<h2>Ocorrências</h2>
<p>{rdo.get('ocorrencias') or 'Nenhuma.'}</p>

<h2>Paralisações</h2>
<p>{rdo.get('paralisacoes') or 'Nenhuma.'}</p>

<h2>Não Conformidades</h2>
<p>{rdo.get('nao_conformidades') or 'Nenhuma.'}</p>

<h2>Mídias ({len(rdo.get('midias', []))} arquivo(s))</h2>
<ul>{midias_html or '<li>Nenhuma mídia.</li>'}</ul>

<div class="rodape">
  Hash do snapshot: {snapshot.get('rdo', {}).get('id', '—')} |
  Versão {snapshot.get('versao_numero','—')} |
  Bloqueado em {snapshot.get('bloqueado_em','—')} |
  PDF gerado em {gerado_em} — documento com valor probatório.
</div>
</body>
</html>"""
