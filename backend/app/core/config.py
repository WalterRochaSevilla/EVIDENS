"""Configuración del backend EVIDENS (URLs asyncpg para FastAPI y psycopg2 para Alembic)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "EVIDENS"
    environment: str = "development"
    secret_key: str
    database_url: str
    cors_origins: list[str] = ["http://localhost:4200", "http://127.0.0.1:4200"]

    @property
    def async_database_url(self) -> str:
        """Transforma la URL de Neon al formato requerido por SQLAlchemy async + asyncpg."""
        url = self.database_url.replace("postgresql+psycopg2://", "postgresql://", 1)
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        url = url.replace("sslmode=require", "ssl=require")
        return url.replace("&channel_binding=require", "").replace("?channel_binding=require&", "?")

    @property
    def sync_database_url(self) -> str:
        """Transforma la URL de Neon al formato síncrono requerido por Alembic + psycopg2."""
        url = self.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return url.replace("ssl=require", "sslmode=require")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
