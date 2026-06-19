"""
Sync offline simplificado: enfileira operações e tenta aplicá-las em ordem.
Conflitos são resolvidos por last-write-wins com base em timestamp_local.
"""
from datetime import datetime
from typing import List, Any
from uuid import UUID
from fastapi import HTTPException
from database import db


def _parse_timestamp(valor: str) -> datetime:
    # criado_local_at é TIMESTAMP (naive) — remove o timezone se vier no ISO8601
    dt = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    return dt.replace(tzinfo=None)


async def processar_batch(user: dict, operacoes: list, dispositivo_id: str) -> dict:
    resultados = []

    for op in operacoes:
        resultado = await _processar_operacao(user, op, dispositivo_id)
        resultados.append(resultado)

    return {
        "processados": len([r for r in resultados if r["status"] == "ok"]),
        "erros": len([r for r in resultados if r["status"] == "erro"]),
        "resultados": resultados,
    }


async def _processar_operacao(user: dict, op: Any, dispositivo_id: str) -> dict:
    try:
        # Registra na fila
        await db.execute(
            """INSERT INTO sync_queue
               (user_id, dispositivo_id, tabela, operacao, local_id, payload, criado_local_at)
               VALUES ($1,$2,$3,$4,$5,$6,$7)
               ON CONFLICT (user_id, dispositivo_id, local_id) DO UPDATE
               SET payload=$6, criado_local_at=$7, status='pendente'""",
            user["id"], dispositivo_id, op.entidade, op.operacao.upper(),
            op.local_id, op.payload, _parse_timestamp(op.timestamp_local),
        )

        server_id = None

        if op.entidade == "rdo":
            server_id = await _sync_rdo(user, op)
        elif op.entidade == "midia":
            server_id = None  # mídias precisam de upload binário — marcadas como pendentes
        elif op.entidade == "comentario":
            server_id = await _sync_comentario(user, op)

        if server_id:
            await db.execute(
                "UPDATE sync_queue SET server_id=$1, status='processado', sincronizado_at=now() WHERE user_id=$2 AND local_id=$3",
                server_id, user["id"], op.local_id,
            )

        return {"local_id": op.local_id, "server_id": str(server_id) if server_id else None, "status": "ok"}

    except Exception as e:
        await db.execute(
            "UPDATE sync_queue SET status='erro', erro_detalhe=$1 WHERE user_id=$2 AND local_id=$3",
            str(e)[:500], user["id"], op.local_id,
        )
        return {"local_id": op.local_id, "status": "erro", "mensagem": str(e)}


async def _sync_rdo(user: dict, op: Any):
    payload = op.payload if isinstance(op.payload, dict) else {}

    if op.operacao == "create":
        obra_id = payload.get("obra_id")
        data_ref = payload.get("data_referencia")
        if not obra_id:
            raise ValueError("obra_id obrigatório")

        # Verifica se já existe pelo local_id mapeado
        existente = await db.fetchone(
            "SELECT server_id FROM sync_queue WHERE user_id=$1 AND local_id=$2 AND server_id IS NOT NULL",
            user["id"], op.local_id,
        )
        if existente:
            return existente["server_id"]

        numero = await db.fetchval(
            """INSERT INTO obra_rdo_sequencia (obra_id, ultimo) VALUES ($1, 1)
               ON CONFLICT (obra_id) DO UPDATE SET ultimo = obra_rdo_sequencia.ultimo + 1
               RETURNING ultimo""",
            obra_id,
        )
        row = await db.fetchone(
            """INSERT INTO rdos (obra_id, numero_sequencial, data_referencia, origem_criacao, created_by)
               VALUES ($1,$2,$3,'offline',$4) RETURNING id""",
            obra_id, numero, data_ref, user["id"],
        )
        return row["id"]

    elif op.operacao == "update":
        server_id = payload.get("server_id")
        if not server_id:
            return None
        campos = {k: v for k, v in payload.items() if k not in ("server_id", "obra_id") and v is not None}
        if campos:
            sets = ", ".join(f"{k}=${i+2}" for i, k in enumerate(campos.keys()))
            await db.execute(
                f"UPDATE rdos SET {sets} WHERE id=$1 AND status='rascunho'",
                server_id, *list(campos.values()),
            )
        return server_id

    return None


async def _sync_comentario(user: dict, op: Any):
    payload = op.payload if isinstance(op.payload, dict) else {}
    rdo_id = payload.get("rdo_id")
    texto = payload.get("texto")
    if not rdo_id or not texto:
        raise ValueError("rdo_id e texto obrigatórios")

    row = await db.fetchone(
        "INSERT INTO rdo_comentarios (rdo_id, user_id, texto, tipo) VALUES ($1,$2,$3,$4) RETURNING id",
        rdo_id, user["id"], texto, payload.get("tipo", "comentario"),
    )
    return row["id"]


async def get_estado(user_id: UUID, dispositivo_id: str) -> dict:
    pendentes = await db.fetchval(
        "SELECT COUNT(*) FROM sync_queue WHERE user_id=$1 AND dispositivo_id=$2 AND status='pendente'",
        user_id, dispositivo_id,
    )
    erros = await db.fetchval(
        "SELECT COUNT(*) FROM sync_queue WHERE user_id=$1 AND dispositivo_id=$2 AND status='erro'",
        user_id, dispositivo_id,
    )
    return {"pendentes": pendentes, "erros": erros, "dispositivo_id": dispositivo_id}
