from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Banco
    database_url: str
    database_service_url: str = ""  # Celery workers privilegiados

    # Auth
    jwt_secret: str
    jwt_expire_minutes: int = 480
    refresh_token_expire_days: int = 30

    # Supabase
    supabase_url: str
    supabase_service_role_key: str

    # D4Sign
    d4sign_token: str = ""
    d4sign_crypt_key: str = ""
    d4sign_webhook_secret: str = ""
    d4sign_base_url: str = "https://sandbox.d4sign.com.br/api/v1"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"

    # E-mail
    resend_api_key: str = ""
    email_from: str = "noreply@suape.gov.br"

    # Push
    firebase_credentials_json: str = ""

    # Clima
    openweather_api_key: str = ""

    # IA
    anthropic_api_key: str = ""

    # App
    app_url: str = "http://localhost:3000"
    environment: str = "development"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
