from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from config import settings
from database import init_db, close_db

# ── Routers ───────────────────────────────────────────────────────────────────
from auth.router import router as auth_router
from users.router import router as users_router
from obras.router import router as obras_router
from rdos.router import router as rdos_router
from assinaturas.router import router as assinaturas_router
from midias.router import router as midias_router
from relatorios.router import router as relatorios_router
from auditoria.router import router as auditoria_router
from notificacoes.router import router as notificacoes_router
from sync.router import router as sync_router
from lgpd.router import router as lgpd_router
from ia.router import router as ia_router


# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="RDO Suape API",
    version="0.1.0",
    description="Sistema de Registro Diário de Obras — Hackathon Suape 2026",
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if not settings.is_production else [settings.app_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-New-Token"],  # sliding JWT renewal
)


# ── Middleware: injeta novo JWT no header quando renovado silenciosamente ─────
@app.middleware("http")
async def sliding_token_middleware(request, call_next):
    response = await call_next(request)
    if hasattr(request.state, "novo_token"):
        response.headers["X-New-Token"] = request.state.novo_token
    return response


# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth_router,          prefix="/auth",          tags=["auth"])
app.include_router(users_router,         prefix="/users",         tags=["users"])
app.include_router(obras_router,         prefix="/obras",         tags=["obras"])
# RDOs: rotas aninhadas /obras/{obra_id}/rdos e /rdos/{rdo_id}
app.include_router(rdos_router,          prefix="/obras/{obra_id}/rdos", tags=["rdos"])
app.include_router(rdos_router,          prefix="/rdos",          tags=["rdos"])
# Mídias: /rdos/{rdo_id}/midias
app.include_router(midias_router,        prefix="/rdos/{rdo_id}/midias", tags=["midias"])
app.include_router(assinaturas_router,   prefix="/assinaturas",   tags=["assinaturas"])
app.include_router(relatorios_router,    prefix="/relatorios",    tags=["relatorios"])
app.include_router(auditoria_router,     prefix="/auditoria",     tags=["auditoria"])
app.include_router(notificacoes_router,  prefix="/notificacoes",  tags=["notificacoes"])
app.include_router(sync_router,          prefix="/sync",          tags=["sync"])
app.include_router(lgpd_router,          prefix="/lgpd",          tags=["lgpd"])
app.include_router(ia_router,            prefix="/ia",            tags=["ia"])


@app.get("/health", tags=["infra"])
async def health():
    return {"status": "ok"}
