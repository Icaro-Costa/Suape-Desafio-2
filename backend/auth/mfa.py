import pyotp


def gerar_segredo_mfa() -> str:
    return pyotp.random_base32()


def verificar_totp(segredo: str, codigo: str) -> bool:
    """Verifica código TOTP com tolerância de ±1 janela (±30s)."""
    return pyotp.TOTP(segredo).verify(codigo, valid_window=1)


def provisioning_uri(segredo: str, email: str) -> str:
    return pyotp.TOTP(segredo).provisioning_uri(email, issuer_name="RDO Suape")
