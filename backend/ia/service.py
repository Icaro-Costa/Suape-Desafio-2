import json
from typing import Optional
from uuid import UUID
from fastapi import HTTPException
from database import db
from config import settings


async def chat(mensagem: str, obra_id: Optional[UUID], rdo_id: Optional[UUID], user: dict) -> dict:
    if not settings.anthropic_api_key:
        raise HTTPException(503, "IA não configurada")

    contexto_parts = []

    if rdo_id:
        rdo = await db.fetchone("SELECT * FROM rdos WHERE id=$1 AND deleted_at IS NULL", rdo_id)
        if rdo:
            contexto_parts.append(f"RDO #{rdo['numero_legivel']} | Status: {rdo['status']} | Data: {rdo['data_referencia']} | Atividades: {rdo['atividades_executadas'] or '—'}")

    if obra_id:
        obra = await db.fetchone("SELECT numero_contrato, objeto_contratual, empresa_contratada FROM obras WHERE id=$1", obra_id)
        if obra:
            contexto_parts.append(f"Obra: {obra['numero_contrato']} — {obra['objeto_contratual']} / {obra['empresa_contratada']}")

        stats = await db.fetchone(
            """SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE status='finalizado') AS finalizados,
               COUNT(*) FILTER (WHERE is_atrasado=true) AS atrasados
               FROM rdos WHERE obra_id=$1 AND deleted_at IS NULL""",
            obra_id,
        )
        if stats:
            contexto_parts.append(f"Estatísticas: {stats['total']} RDOs totais, {stats['finalizados']} finalizados, {stats['atrasados']} atrasados")

    contexto = "\n".join(contexto_parts) or "Sem contexto específico fornecido."

    import httpx
    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 1024,
        "system": (
            "Você é um assistente especializado em gestão de obras públicas do Porto de Suape. "
            "Ajude gestores e fiscais a entender dados de RDOs (Relatórios Diários de Obra). "
            "Seja objetivo, use linguagem técnica mas acessível. Responda sempre em português."
        ),
        "messages": [
            {"role": "user", "content": f"Contexto da obra/RDO:\n{contexto}\n\nPergunta: {mensagem}"}
        ],
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            json=payload,
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
            },
        )

    if resp.status_code != 200:
        raise HTTPException(502, f"Erro IA: {resp.text}")

    data = resp.json()
    return {"resposta": data["content"][0]["text"], "model": data.get("model")}


async def get_clima(lat: float, lon: float) -> dict:
    if not settings.openweather_api_key:
        return {"erro": "OpenWeather não configurado", "lat": lat, "lon": lon}

    import httpx
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "lat": lat, "lon": lon,
                "appid": settings.openweather_api_key,
                "units": "metric", "lang": "pt_br",
            },
        )

    if resp.status_code != 200:
        raise HTTPException(502, f"OpenWeather: {resp.text}")

    d = resp.json()
    return {
        "descricao": d["weather"][0]["description"],
        "temperatura": d["main"]["temp"],
        "umidade": d["main"]["humidity"],
        "vento_kmh": round(d["wind"]["speed"] * 3.6, 1),
        "icone": d["weather"][0]["icon"],
        "cidade": d.get("name"),
    }


async def gerar_alertas(obra_id: UUID, user: dict) -> dict:
    alertas = []

    # RDOs atrasados
    atrasados = await db.fetchval(
        "SELECT COUNT(*) FROM rdos WHERE obra_id=$1 AND is_atrasado=true AND deleted_at IS NULL",
        obra_id,
    )
    if atrasados > 0:
        alertas.append({"nivel": "critico", "mensagem": f"{atrasados} RDO(s) atrasado(s) não enviados", "tipo": "atraso_rdo"})

    # RDOs há mais de 3 dias em revisão
    em_revisao_bloqueados = await db.fetchval(
        """SELECT COUNT(*) FROM rdos
           WHERE obra_id=$1
             AND status IN ('em_revisao_externo','em_aprovacao_suape')
             AND deleted_at IS NULL
             AND enviado_revisao_at < now() - interval '3 days'""",
        obra_id,
    )
    if em_revisao_bloqueados > 0:
        alertas.append({"nivel": "atencao", "mensagem": f"{em_revisao_bloqueados} RDO(s) aguardando aprovação há mais de 3 dias", "tipo": "revisao_lenta"})

    # Obra expirada
    obra = await db.fetchone("SELECT vigencia_status, data_fim FROM obras WHERE id=$1", obra_id)
    if obra and obra["vigencia_status"] == "expirada":
        alertas.append({"nivel": "critico", "mensagem": f"Obra expirou em {obra['data_fim']}", "tipo": "obra_expirada"})

    return {"obra_id": str(obra_id), "alertas": alertas, "total": len(alertas)}


async def get_dashboard(user: dict) -> dict:
    if user["role"] == "super_admin":
        obras_q = "SELECT id FROM obras WHERE deleted_at IS NULL"
        obras_ids = [r["id"] for r in await db.fetchall(obras_q)]
    elif user["role"] == "admin":
        obras_ids = [r["obra_id"] for r in await db.fetchall(
            "SELECT obra_id FROM admin_escopo WHERE admin_id=$1 AND revoked_at IS NULL", user["id"]
        )]
    else:
        obras_ids = [r["obra_id"] for r in await db.fetchall(
            "SELECT obra_id FROM user_obra_permissao WHERE user_id=$1 AND revoked_at IS NULL", user["id"]
        )]

    if not obras_ids:
        return {"obras": 0, "rdos": {}, "pendencias": 0}

    placeholders = ",".join(f"${i+1}" for i in range(len(obras_ids)))
    stats = await db.fetchone(
        f"""SELECT
              COUNT(*) AS total,
              COUNT(*) FILTER (WHERE status='rascunho') AS rascunho,
              COUNT(*) FILTER (WHERE status='em_revisao_externo') AS em_revisao_externo,
              COUNT(*) FILTER (WHERE status='em_aprovacao_suape') AS em_aprovacao_suape,
              COUNT(*) FILTER (WHERE status='bloqueado') AS bloqueado,
              COUNT(*) FILTER (WHERE status='em_assinatura') AS em_assinatura,
              COUNT(*) FILTER (WHERE status='finalizado') AS finalizado,
              COUNT(*) FILTER (WHERE is_atrasado=true) AS atrasados
            FROM rdos
            WHERE obra_id IN ({placeholders}) AND deleted_at IS NULL""",
        *obras_ids,
    )

    return {
        "obras": len(obras_ids),
        "rdos": dict(stats) if stats else {},
        "pendencias": (
            (stats["em_revisao_externo"] or 0) + (stats["em_aprovacao_suape"] or 0)
        ) if stats else 0,
    }
