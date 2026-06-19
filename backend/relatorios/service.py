import json
from datetime import date
from typing import Optional, Tuple
from uuid import UUID
from fastapi import HTTPException
from database import db
from config import settings


async def gerar_pdf_rdo(rdo_id: UUID, user: dict) -> Tuple[bytes, str]:
    """
    Retorna PDF da versão bloqueada (se existir) ou gera on-demand para rascunhos.
    """
    rdo = await db.fetchone(
        """SELECT r.*, rv.pdf_base_path, rv.snapshot_json, rv.numero_versao
           FROM rdos r
           LEFT JOIN rdo_versoes rv ON rv.id = r.current_version_id
           WHERE r.id=$1 AND r.deleted_at IS NULL""",
        rdo_id,
    )
    if not rdo:
        raise HTTPException(404, "RDO não encontrado")

    # Se tem PDF gerado no storage, baixa
    if rdo["pdf_base_path"]:
        import httpx
        url = f"{settings.supabase_url}/storage/v1/object/documentos/{rdo['pdf_base_path']}"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                url,
                headers={"Authorization": f"Bearer {settings.supabase_service_role_key}"},
            )
        if resp.status_code == 200:
            filename = f"RDO_{rdo['numero_legivel'] or rdo_id}.pdf"
            return resp.content, filename

    # Gera on-demand com WeasyPrint a partir do snapshot ou dados atuais
    if rdo["snapshot_json"]:
        snapshot = json.loads(rdo["snapshot_json"])
    else:
        # Monta snapshot mínimo para rascunho
        obra = await db.fetchone("SELECT * FROM obras WHERE id=$1", rdo["obra_id"])
        snapshot = {
            "versao_numero": 0,
            "bloqueado_em": "rascunho",
            "bloqueado_por": str(user["id"]),
            "rdo": {
                "id": str(rdo["id"]),
                "obra": {
                    "numero_contrato": obra["numero_contrato"] if obra else "—",
                    "objeto_contratual": obra["objeto_contratual"] if obra else "—",
                    "empresa_contratada": obra["empresa_contratada"] if obra else "—",
                    "fiscal_suape_id": None,
                },
                "data_referencia": rdo["data_referencia"].isoformat() if rdo["data_referencia"] else None,
                "atividades_executadas": rdo["atividades_executadas"],
                "efetivo": rdo["efetivo"],
                "equipamentos": rdo["equipamentos"],
                "ocorrencias": rdo["ocorrencias"],
                "paralisacoes": rdo["paralisacoes"],
                "nao_conformidades": rdo["nao_conformidades"],
                "comentarios": rdo["comentarios"],
                "campos_extras": rdo["campos_extras"],
                "midias": [],
            },
        }

    from workers.tasks_pdf import _renderizar_html
    from weasyprint import HTML as WP_HTML

    html = _renderizar_html(snapshot, snapshot.get("rdo", {}))
    pdf_bytes = WP_HTML(string=html, base_url=settings.app_url).write_pdf()
    filename = f"RDO_{rdo['numero_legivel'] or rdo_id}_rascunho.pdf"
    return pdf_bytes, filename


async def gerar_pdf_consolidado(
    obra_id: UUID,
    data_inicio: Optional[date],
    data_fim: Optional[date],
    user: dict,
) -> Tuple[bytes, str]:
    filtros = ["r.obra_id=$1 AND r.deleted_at IS NULL"]
    params = [str(obra_id)]
    n = 2

    if data_inicio:
        filtros.append(f"r.data_referencia >= ${n}"); params.append(data_inicio); n += 1
    if data_fim:
        filtros.append(f"r.data_referencia <= ${n}"); params.append(data_fim); n += 1

    rdos = await db.fetchall(
        f"""SELECT r.*, rv.snapshot_json
            FROM rdos r
            LEFT JOIN rdo_versoes rv ON rv.id = r.current_version_id
            WHERE {' AND '.join(filtros)}
            ORDER BY r.data_referencia""",
        *params,
    )
    obra = await db.fetchone("SELECT * FROM obras WHERE id=$1", obra_id)
    if not obra:
        raise HTTPException(404, "Obra não encontrada")

    from weasyprint import HTML as WP_HTML
    from datetime import datetime, timezone

    linhas = ""
    for r in rdos:
        snap = json.loads(r["snapshot_json"]) if r["snapshot_json"] else {}
        rdo_snap = snap.get("rdo", {})
        linhas += f"""<tr>
          <td>{r['data_referencia']}</td>
          <td>{r['numero_legivel'] or '—'}</td>
          <td>{r['status']}</td>
          <td>{(rdo_snap.get('atividades_executadas') or r['atividades_executadas'] or '—')[:80]}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="UTF-8">
<style>
  body {{ font-family: Arial, sans-serif; font-size: 10pt; margin: 2cm; }}
  h1 {{ font-size: 13pt; text-align: center; }}
  table {{ width: 100%; border-collapse: collapse; }}
  td, th {{ border: 1px solid #aaa; padding: 3px 6px; }}
  th {{ background: #e0e0e0; }}
</style>
</head>
<body>
<h1>Relatório Consolidado de RDOs</h1>
<p><strong>Contrato:</strong> {obra['numero_contrato']} | <strong>Obra:</strong> {obra['objeto_contratual']}</p>
<p><strong>Empresa:</strong> {obra['empresa_contratada']} | <strong>Período:</strong> {data_inicio or 'início'} a {data_fim or 'atual'}</p>
<table>
  <tr><th>Data</th><th>RDO</th><th>Status</th><th>Atividades (resumo)</th></tr>
  {linhas or '<tr><td colspan="4">Nenhum RDO no período.</td></tr>'}
</table>
<p style="font-size:8pt;color:#666;margin-top:1cm">
  Gerado em {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M UTC')} — SUAPE RDO Digital
</p>
</body></html>"""

    pdf_bytes = WP_HTML(string=html, base_url=settings.app_url).write_pdf()
    filename = f"Consolidado_{obra['numero_contrato'].replace('/', '-')}_{data_inicio or 'inicio'}_{data_fim or 'atual'}.pdf"
    return pdf_bytes, filename


async def indicadores_obra(obra_id: UUID, user: dict) -> dict:
    obra = await db.fetchone(
        "SELECT id, numero_contrato, objeto_contratual, data_inicio, data_fim FROM obras WHERE id=$1",
        obra_id,
    )
    if not obra:
        raise HTTPException(404, "Obra não encontrada")

    stats = await db.fetchone(
        """SELECT
             COUNT(*) AS total_rdos,
             COUNT(*) FILTER (WHERE status='finalizado') AS finalizados,
             COUNT(*) FILTER (WHERE status='rascunho') AS rascunhos,
             COUNT(*) FILTER (WHERE status IN ('em_revisao_externo','em_aprovacao_suape')) AS em_revisao,
             COUNT(*) FILTER (WHERE is_atrasado=true) AS atrasados
           FROM rdos WHERE obra_id=$1 AND deleted_at IS NULL""",
        obra_id,
    )

    clima = await db.fetchall(
        """SELECT condicao_climatica, COUNT(*) AS ocorrencias
           FROM rdos WHERE obra_id=$1 AND deleted_at IS NULL AND condicao_climatica IS NOT NULL
           GROUP BY condicao_climatica ORDER BY ocorrencias DESC""",
        obra_id,
    )

    return {
        "obra": dict(obra),
        "rdos": dict(stats),
        "distribuicao_clima": [dict(c) for c in clima],
    }
