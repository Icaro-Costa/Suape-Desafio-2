from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from auth.dependencies import get_current_user
from auth.jwt import criar_jwt
from auth.mfa import gerar_segredo_mfa, verificar_totp, provisioning_uri
from auth.schemas import LoginSchema, MFAVerifySchema
from auth.service import (
    autenticar_usuario,
    criar_refresh_token,
    registrar_tentativa_login,
    rotacionar_refresh_token,
    verificar_bloqueio,
)
from database import db

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)

_COOKIE_OPTS = dict(httponly=True, secure=True, samesite="strict", max_age=30 * 24 * 3600)


@router.post("/login")
@limiter.limit("20/minute")
async def login(request: Request, body: LoginSchema):
    await verificar_bloqueio(body.email)

    user = await autenticar_usuario(body.email, body.password)
    sucesso = user is not None

    await registrar_tentativa_login(body.email, request.client.host, sucesso)

    if not sucesso:
        raise_credenciais_invalidas()

    # MFA obrigatório se habilitado
    if user["mfa_enabled"]:
        if not body.totp_code:
            return JSONResponse({"mfa_required": True}, status_code=200)
        if not verificar_totp(user["mfa_secret"], body.totp_code):
            await registrar_tentativa_login(body.email, request.client.host, False)
            raise_credenciais_invalidas()

    # Login bem-sucedido — limpa histórico de falhas recentes
    await db.execute(
        "DELETE FROM login_tentativas WHERE email=$1 AND NOT sucesso", body.email
    )

    user = dict(user)
    access_token = criar_jwt(user)
    refresh_token = await criar_refresh_token(user, request.headers.get("user-agent", ""))

    response = JSONResponse({"access_token": access_token, "token_type": "bearer"})
    response.set_cookie("refresh_token", refresh_token, **_COOKIE_OPTS)
    return response


@router.post("/refresh")
async def refresh(request: Request, response: Response):
    rt = request.cookies.get("refresh_token")
    if not rt:
        from fastapi import HTTPException
        raise HTTPException(401, "Sem refresh token")

    user, novo_rt = await rotacionar_refresh_token(rt, request.headers.get("user-agent", ""))
    novo_jwt = criar_jwt(user)

    response.set_cookie("refresh_token", novo_rt, **_COOKIE_OPTS)
    return {"access_token": novo_jwt, "token_type": "bearer"}


@router.post("/logout")
async def logout(request: Request, response: Response, user=Depends(get_current_user)):
    rt = request.cookies.get("refresh_token")
    if rt:
        import hashlib
        rt_hash = hashlib.sha256(rt.encode()).hexdigest()
        await db.execute(
            "UPDATE refresh_tokens SET revogado_at=now() WHERE token_hash=$1", rt_hash
        )
    response.delete_cookie("refresh_token")
    return {"status": "ok"}


@router.post("/mfa/setup")
async def setup_mfa(user=Depends(get_current_user)):
    """Gera segredo TOTP. MFA só é ativado após confirmação via /mfa/ativar."""
    segredo = gerar_segredo_mfa()
    await db.execute("UPDATE public.users SET mfa_secret=$1 WHERE id=$2", segredo, user["id"])
    return {"qr_uri": provisioning_uri(segredo, user["email"])}


@router.post("/mfa/ativar")
async def ativar_mfa(body: MFAVerifySchema, user=Depends(get_current_user)):
    """Confirma o primeiro código TOTP e ativa MFA para a conta."""
    if not user["mfa_secret"]:
        from fastapi import HTTPException
        raise HTTPException(400, "Chame /auth/mfa/setup primeiro")
    if not verificar_totp(user["mfa_secret"], body.codigo):
        from fastapi import HTTPException
        raise HTTPException(401, "Código inválido")
    await db.execute("UPDATE public.users SET mfa_enabled=true WHERE id=$1", user["id"])
    return {"mfa_enabled": True}


@router.post("/mfa/desativar")
async def desativar_mfa(body: MFAVerifySchema, user=Depends(get_current_user)):
    if not verificar_totp(user["mfa_secret"], body.codigo):
        from fastapi import HTTPException
        raise HTTPException(401, "Código inválido")
    await db.execute(
        "UPDATE public.users SET mfa_enabled=false, mfa_secret=NULL WHERE id=$1", user["id"]
    )
    return {"mfa_enabled": False}


@router.get("/me")
async def me(user=Depends(get_current_user)):
    return {k: v for k, v in user.items() if k not in ("password_hash", "mfa_secret")}


# ── Helpers ───────────────────────────────────────────────────────────────────
def raise_credenciais_invalidas():
    from fastapi import HTTPException
    raise HTTPException(401, "Credenciais inválidas")
