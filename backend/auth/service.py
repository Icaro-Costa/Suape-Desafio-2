import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from passlib.context import CryptContext

from config import settings
from database import db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

MAX_TENTATIVAS_5MIN = 3
MAX_TENTATIVAS_TOTAL = 9


def hash_senha(senha: str) -> str:
    return pwd_context.hash(senha)


def verificar_senha(senha: str, hash_: str) -> bool:
    return pwd_context.verify(senha, hash_)


async def autenticar_usuario(email: str, password: str):
    """Retorna o row do usuário ou None se credenciais inválidas."""
    user = await db.fetchone(
        "SELECT * FROM public.users WHERE email=$1 AND is_active=true AND deleted_at IS NULL",
        email,
    )
    if not user:
        return None
    if not verificar_senha(password, user["password_hash"]):
        return None
    return user


# ── Brute-force ───────────────────────────────────────────────────────────────

async def registrar_tentativa_login(email: str, ip: str, sucesso: bool):
    await db.execute(
        "INSERT INTO login_tentativas (email, ip_address, sucesso) VALUES ($1, $2, $3)",
        email, ip, sucesso,
    )


async def verificar_bloqueio(email: str):
    status = await db.fetchone(
        "SELECT * FROM login_bloqueio_status WHERE email=$1", email
    )
    if not status:
        return

    if status["falhas_24h"] >= MAX_TENTATIVAS_TOTAL:
        await _bloquear_conta(email)
        raise HTTPException(
            423,
            "Conta bloqueada por excesso de tentativas. Um administrador foi notificado.",
        )

    if status["falhas_5min"] >= MAX_TENTATIVAS_5MIN:
        raise HTTPException(
            429,
            "Muitas tentativas em pouco tempo. Aguarde 5 minutos antes de tentar novamente.",
        )


async def _bloquear_conta(email: str):
    await db.execute(
        "UPDATE public.users SET is_active=false WHERE email=$1", email
    )


# ── Refresh tokens ────────────────────────────────────────────────────────────

async def criar_refresh_token(user: dict, dispositivo: str) -> str:
    rt = secrets.token_urlsafe(64)
    rt_hash = hashlib.sha256(rt.encode()).hexdigest()
    # refresh_tokens.expira_at é TIMESTAMP (naive) — asyncpg rejeita datetime com tz aqui
    expira_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=settings.refresh_token_expire_days)
    await db.execute(
        """INSERT INTO refresh_tokens (user_id, token_hash, dispositivo, expira_at)
           VALUES ($1, $2, $3, $4)""",
        user["id"], rt_hash, dispositivo, expira_at,
    )
    return rt


async def rotacionar_refresh_token(rt: str, dispositivo: str) -> tuple[dict, str]:
    """Valida e invalida o token atual; retorna (user, novo_rt)."""
    rt_hash = hashlib.sha256(rt.encode()).hexdigest()
    registro = await db.fetchone(
        """SELECT * FROM refresh_tokens
           WHERE token_hash=$1 AND revogado_at IS NULL AND expira_at > now()""",
        rt_hash,
    )
    if not registro:
        raise HTTPException(401, "Refresh token inválido ou expirado. Faça login novamente.")

    user = await db.fetchone(
        "SELECT * FROM public.users WHERE id=$1 AND is_active=true AND deleted_at IS NULL",
        registro["user_id"],
    )
    if not user:
        raise HTTPException(403, "Usuário inativo")

    await db.execute(
        "UPDATE refresh_tokens SET usado_at=now(), revogado_at=now() WHERE id=$1",
        registro["id"],
    )

    novo_rt = await criar_refresh_token(dict(user), dispositivo)
    return dict(user), novo_rt
