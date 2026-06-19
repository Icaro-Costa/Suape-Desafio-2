from datetime import datetime, timedelta, timezone

from typing import Optional

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer

from auth.jwt import verify_jwt, criar_jwt
from database import db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Capacidades que podem ser concedidas/revogadas por usuário, independente do cargo.
CAPACIDADES_LABELS = {
    "gerenciar_usuarios": "Criar e editar usuários",
    "desativar_usuarios": "Ativar/desativar/desbloquear usuários",
    "gerenciar_permissoes": "Conceder ou revogar permissões de outros usuários",
    "gerenciar_obras": "Criar e editar obras/contratos",
    "aprovar_rdo": "Aprovar e bloquear RDOs",
    "ver_auditoria": "Visualizar trilha de auditoria",
    "gerar_relatorios": "Gerar relatórios e PDFs consolidados",
}
CAPACIDADES_VALIDAS = set(CAPACIDADES_LABELS.keys())

# Capacidades padrão de cada cargo — servem de base; um usuário pode ter
# capacidades extras concedidas (true) ou capacidades padrão revogadas (false)
# via users.permissoes_extra, sobrepondo o cargo.
CAPACIDADES_PADRAO_POR_ROLE: dict[str, set[str]] = {
    "super_admin": set(CAPACIDADES_VALIDAS),
    "admin": {"gerenciar_usuarios", "desativar_usuarios", "gerenciar_obras", "ver_auditoria", "gerar_relatorios"},
    "gestor": {"gerar_relatorios"},
    "fiscal_suape": {"aprovar_rdo", "ver_auditoria", "gerar_relatorios"},
    "fiscal_externo": {"gerar_relatorios"},
    "participante": set(),
    "fornecedor": set(),
    "consulta": {"gerar_relatorios"},
    "auditor": {"ver_auditoria", "gerar_relatorios"},
}


def tem_capacidade(user: dict, capacidade: str) -> bool:
    """
    True se o usuário pode exercer a capacidade — considera primeiro a
    sobreposição individual (permissoes_extra) e só depois o padrão do cargo.
    super_admin sempre tem acesso total.
    """
    if user.get("role") == "super_admin":
        return True
    extra = user.get("permissoes_extra") or {}
    if isinstance(extra, str):
        import json

        try:
            extra = json.loads(extra)
        except ValueError:
            extra = {}
    if capacidade in extra:
        return bool(extra[capacidade])
    return capacidade in CAPACIDADES_PADRAO_POR_ROLE.get(user.get("role"), set())


async def get_current_user(request: Request, token: str = Depends(oauth2_scheme)) -> dict:
    payload = verify_jwt(token)

    user = await db.fetchone(
        "SELECT * FROM public.users WHERE id=$1 AND is_active=true AND deleted_at IS NULL",
        payload["sub"],
    )
    if not user:
        raise HTTPException(403, "Usuário inativo ou não encontrado")

    user = dict(user)

    # Sliding expiration: renova silenciosamente se restar menos de 2h
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    if exp - datetime.now(timezone.utc) < timedelta(hours=2):
        request.state.novo_token = criar_jwt(user)

    return user


async def get_role_na_obra(user: dict, obra_id) -> Optional[str]:
    """Retorna o role do usuário naquela obra. None = sem acesso."""
    if user["role"] in ("super_admin", "admin"):
        return user["role"]
    row = await db.fetchone(
        """SELECT role FROM user_obra_permissao
           WHERE user_id=$1 AND obra_id=$2 AND revoked_at IS NULL""",
        user["id"], obra_id,
    )
    return row["role"] if row else None


async def exigir_role_na_obra(user: dict, obra_id, roles: list[str]):
    role = await get_role_na_obra(user, obra_id)
    if role not in roles:
        raise HTTPException(403, f"Requer um dos perfis: {roles}")
    return role


async def validar_escopo_admin(admin: dict, obra_id):
    if admin["role"] == "super_admin":
        return True
    if admin["role"] != "admin":
        raise HTTPException(403, "Sem permissão")
    escopo = await db.fetchone(
        "SELECT 1 FROM admin_escopo WHERE admin_id=$1 AND obra_id=$2 AND revoked_at IS NULL",
        admin["id"], obra_id,
    )
    if not escopo:
        raise HTTPException(403, "Obra fora do seu escopo")
