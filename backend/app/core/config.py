"""Configuración del backend EVIDENS (Neon async/sync, JWT, CORS y almacenamiento local/R2)."""

import json

from pydantic_settings import BaseSettings, SettingsConfigDict

_PG_SCHEME = "postgresql://"
_PG_ASYNCPG_SCHEME = "postgresql+asyncpg://"
_PG_PSYCOPG2_SCHEME = "postgresql+psycopg2://"


class Settings(BaseSettings):
    app_name: str = "EVIDENS"
    environment: str = "development"
    secret_key: str = ""
    jwt_secret_key: str = ""
    jwt_expire_minutes: int = 480
    database_url: str
    cors_origins: str = "http://localhost:4200,http://127.0.0.1:4200"
    storage_backend: str = "local"
    r2_endpoint_url: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = ""

    @property
    def effective_jwt_secret(self) -> str:
        return self.jwt_secret_key.strip() or self.secret_key

    @property
    def cors_origins_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw:
            return ["http://localhost:4200"]
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(o).strip() for o in parsed if str(o).strip()]
            except json.JSONDecodeError:
                pass
        return [item.strip() for item in raw.split(",") if item.strip()]

    @property
    def async_database_url(self) -> str:
        """Transforma la URL de Neon al formato requerido por SQLAlchemy async + asyncpg."""
        url = self.database_url.replace(_PG_PSYCOPG2_SCHEME, _PG_SCHEME, 1)
        url = url.replace(_PG_SCHEME, _PG_ASYNCPG_SCHEME, 1)
        url = url.replace("sslmode=require", "ssl=require")
        return url.replace("&channel_binding=require", "").replace("?channel_binding=require&", "?")

    @property
    def sync_database_url(self) -> str:
        """Transforma la URL de Neon al formato síncrono requerido por Alembic + psycopg2."""
        url = self.database_url.replace(_PG_ASYNCPG_SCHEME, _PG_SCHEME, 1)
        url = url.replace(_PG_SCHEME, _PG_PSYCOPG2_SCHEME, 1)
        return url.replace("ssl=require", "sslmode=require")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
