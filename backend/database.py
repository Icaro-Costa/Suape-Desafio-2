"""
Conexão ao banco via asyncpg.

Dois pools:
  - db_pool       → suape_api (não-superusuário, respeita RLS)
  - db_pool_svc   → service_role (Celery workers com escrita privilegiada)

db_session_com_contexto injeta o JWT do usuário na sessão via set_config,
garantindo que as políticas RLS funcionem corretamente com conexão direta.
"""
import json
import asyncpg
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from config import settings

# ── Pools globais (inicializados em startup) ─────────────────────────────────
db_pool: Optional[asyncpg.Pool] = None
db_pool_svc: Optional[asyncpg.Pool] = None


async def _registrar_codecs_jsonb(conn: asyncpg.Connection):
    """JSONB trafega como dict/list em Python em vez de string crua."""
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog", format="text"
    )


async def init_db():
    global db_pool, db_pool_svc
    db_pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=2,
        max_size=10,
        command_timeout=30,
        init=_registrar_codecs_jsonb,
    )
    if settings.database_service_url:
        db_pool_svc = await asyncpg.create_pool(
            dsn=settings.database_service_url,
            min_size=1,
            max_size=5,
            command_timeout=30,
            init=_registrar_codecs_jsonb,
        )


async def close_db():
    if db_pool:
        await db_pool.close()
    if db_pool_svc:
        await db_pool_svc.close()


# ── Wrapper conveniente ───────────────────────────────────────────────────────
class DB:
    """Atalho para operações simples fora de transação explícita."""

    async def fetchone(self, query: str, *args):
        async with db_pool.acquire() as conn:
            return await conn.fetchrow(query, *args)

    async def fetchall(self, query: str, *args):
        async with db_pool.acquire() as conn:
            return await conn.fetch(query, *args)

    async def fetchval(self, query: str, *args):
        async with db_pool.acquire() as conn:
            return await conn.fetchval(query, *args)

    async def execute(self, query: str, *args):
        async with db_pool.acquire() as conn:
            return await conn.execute(query, *args)


db = DB()


# ── Transação com contexto RLS ────────────────────────────────────────────────
def _anonimizar_ip(ip: str) -> str:
    """Zera o último octeto do IPv4 para pseudonimização."""
    partes = ip.split(".")
    if len(partes) == 4:
        partes[-1] = "0"
        return ".".join(partes)
    return ip  # IPv6 — retorna sem modificar por ora


@asynccontextmanager
async def db_session_com_contexto(user, request) -> AsyncGenerator[asyncpg.Connection, None]:
    """
    Abre uma transação e injeta o contexto JWT do usuário antes de qualquer operação.
    set_config com local=true → válido apenas para esta transação.

    Uso:
        async with db_session_com_contexto(user, request) as conn:
            await conn.execute("UPDATE rdos SET ...", ...)
    """
    ip = _anonimizar_ip(request.client.host if request.client else "0.0.0.0")
    ua = request.headers.get("user-agent", "")

    async with db_pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('request.jwt.claim.sub', $1, true)", str(user["id"])
            )
            await conn.execute(
                "SELECT set_config('request.jwt.claim.app_role', $1, true)", user["role"]
            )
            await conn.execute(
                "SELECT set_config('request.jwt.claims', $1, true)",
                json.dumps({"sub": str(user["id"]), "role": "authenticated", "app_role": user["role"]}),
            )
            await conn.execute("SELECT set_config('app.request_ip', $1, true)", ip)
            await conn.execute("SELECT set_config('app.request_ua', $1, true)", ua)
            yield conn
