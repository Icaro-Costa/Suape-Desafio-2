import csv
import io
import json
from typing import Optional
from uuid import UUID
from fastapi import HTTPException
from database import db
from config import settings


async def listar_logs(
    tabela: Optional[str],
    operacao: Optional[str],
    user_id: Optional[UUID],
    obra_id: Optional[UUID],
    data_inicio: Optional[str],
    data_fim: Optional[str],
    pagina: int,
    por_pagina: int,
) -> dict:
    filtros = ["1=1"]
    params = []
    n = 1

    if tabela:
        filtros.append(f"table_name=${n}"); params.append(tabela); n += 1
    if operacao:
        filtros.append(f"action=${n}"); params.append(operacao); n += 1
    if user_id:
        filtros.append(f"user_id=${n}"); params.append(user_id); n += 1
    if obra_id:
        filtros.append(
            f"""(
                record_id = ${n}
                OR record_id IN (SELECT id FROM rdos WHERE obra_id=${n})
                OR record_id IN (SELECT id FROM rdo_midias rm JOIN rdos r ON r.id=rm.rdo_id WHERE r.obra_id=${n})
            )"""
        )
        params.append(obra_id); n += 1
    if data_inicio:
        filtros.append(f"created_at >= ${n}"); params.append(data_inicio); n += 1
    if data_fim:
        filtros.append(f"created_at <= ${n}"); params.append(data_fim); n += 1

    where = " AND ".join(filtros)
    offset = (pagina - 1) * por_pagina

    total = await db.fetchval(f"SELECT COUNT(*) FROM audit_log_completo WHERE {where}", *params)
    rows = await db.fetchall(
        f"""SELECT id, created_at, action, table_name, record_id, old_data, new_data,
                   user_id, user_nome, user_email, ip_address, user_agent, anonimizado
            FROM audit_log_completo WHERE {where}
            ORDER BY created_at DESC
            LIMIT {por_pagina} OFFSET {offset}""",
        *params,
    )
    return {
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "dados": [dict(r) for r in rows],
    }


async def resumo(data_inicio: Optional[str], data_fim: Optional[str]) -> dict:
    """Estatisticas agregadas para o painel de auditoria: por acao, tabela e usuario."""
    filtros = ["1=1"]
    params = []
    n = 1
    if data_inicio:
        filtros.append(f"created_at >= ${n}"); params.append(data_inicio); n += 1
    if data_fim:
        filtros.append(f"created_at <= ${n}"); params.append(data_fim); n += 1
    where = " AND ".join(filtros)

    por_acao = await db.fetchall(
        f"SELECT action, COUNT(*) AS total FROM audit_log WHERE {where} GROUP BY action ORDER BY total DESC",
        *params,
    )
    por_tabela = await db.fetchall(
        f"SELECT table_name, COUNT(*) AS total FROM audit_log WHERE {where} GROUP BY table_name ORDER BY total DESC",
        *params,
    )
    top_usuarios = await db.fetchall(
        f"""SELECT al.user_id, COALESCE(u.nome, 'Sistema') AS nome, COUNT(*) AS total
            FROM audit_log al
            LEFT JOIN public.users u ON u.id = al.user_id
            WHERE {where}
            GROUP BY al.user_id, u.nome
            ORDER BY total DESC
            LIMIT 10""",
        *params,
    )
    por_dia = await db.fetchall(
        f"""SELECT date_trunc('day', created_at)::date AS dia, COUNT(*) AS total
            FROM audit_log WHERE {where}
            GROUP BY dia ORDER BY dia DESC LIMIT 30""",
        *params,
    )
    totais = await db.fetchone(
        f"""SELECT COUNT(*) AS total_eventos,
                   COUNT(DISTINCT user_id) AS usuarios_distintos,
                   COUNT(*) FILTER (WHERE action ILIKE '%delete%' OR action ILIKE '%exclu%') AS exclusoes,
                   COUNT(*) FILTER (WHERE user_id IS NULL) AS eventos_sistema
            FROM audit_log WHERE {where}""",
        *params,
    )

    return {
        "totais": dict(totais) if totais else {},
        "por_acao": [dict(r) for r in por_acao],
        "por_tabela": [dict(r) for r in por_tabela],
        "top_usuarios": [dict(r) for r in top_usuarios],
        "por_dia": [dict(r) for r in por_dia],
    }


async def get_log_detalhe(log_id: UUID) -> dict:
    row = await db.fetchone(
        """SELECT id, created_at, action, table_name, record_id, old_data, new_data,
                  user_id, user_nome, user_email, ip_address, user_agent, anonimizado
           FROM audit_log_completo WHERE id=$1""",
        log_id,
    )
    if not row:
        raise HTTPException(404, "Registro de auditoria não encontrado")
    return dict(row)


async def exportar(formato: str, tabela: Optional[str], data_inicio: Optional[str], data_fim: Optional[str]):
    filtros = ["1=1"]
    params = []
    n = 1

    if tabela:
        filtros.append(f"table_name=${n}"); params.append(tabela); n += 1
    if data_inicio:
        filtros.append(f"created_at >= ${n}"); params.append(data_inicio); n += 1
    if data_fim:
        filtros.append(f"created_at <= ${n}"); params.append(data_fim); n += 1

    rows = await db.fetchall(
        f"""SELECT id, created_at, action, table_name, record_id, user_id, user_nome,
                   user_email, ip_address, user_agent, old_data, new_data
            FROM audit_log_completo WHERE {' AND '.join(filtros)}
            ORDER BY created_at DESC LIMIT 10000""",
        *params,
    )
    dados_lista = [dict(r) for r in rows]

    if formato == "json":
        content = json.dumps(dados_lista, ensure_ascii=False, default=str).encode("utf-8")
        return content, "application/json", "audit_log.json"

    # CSV
    buf = io.StringIO()
    if dados_lista:
        writer = csv.DictWriter(buf, fieldnames=dados_lista[0].keys())
        writer.writeheader()
        writer.writerows(dados_lista)
    return buf.getvalue().encode("utf-8"), "text/csv", "audit_log.csv"


async def analisar_com_ia(pergunta: str, obra_id: Optional[UUID]) -> dict:
    if not settings.anthropic_api_key:
        raise HTTPException(503, "IA não configurada (ANTHROPIC_API_KEY ausente)")

    if obra_id:
        rows = await db.fetchall(
            """SELECT table_name, action, user_id, created_at, new_data
               FROM audit_log
               WHERE new_data->>'obra_id' = $1 OR record_id = $2
               ORDER BY created_at DESC LIMIT 100""",
            str(obra_id), obra_id,
        )
    else:
        rows = await db.fetchall(
            """SELECT table_name, action, user_id, created_at, new_data
               FROM audit_log ORDER BY created_at DESC LIMIT 100""",
        )
    contexto = json.dumps([dict(r) for r in rows], ensure_ascii=False, default=str)

    import httpx
    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 1024,
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Você é um auditor especializado em obras públicas. "
                    f"Analise os seguintes logs de auditoria do sistema RDO SUAPE e responda: {pergunta}\n\n"
                    f"Logs (JSON):\n{contexto[:8000]}"
                ),
            }
        ],
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            json=payload,
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
        )
    if resp.status_code != 200:
        raise HTTPException(502, f"Erro na API IA: {resp.text}")

    data = resp.json()
    resposta = data["content"][0]["text"] if data.get("content") else "Sem resposta"
    return {"resposta": resposta, "logs_analisados": len(rows)}
