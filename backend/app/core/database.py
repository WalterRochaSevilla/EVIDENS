"""Motor SQLAlchemy asíncrono (asyncpg) y base declarativa para los 5 modelos EVIDENS."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

_connect_args: dict[str, int] = (
    {"statement_cache_size": 0} if "-pooler" in settings.async_database_url else {}
)

engine = create_async_engine(
    settings.async_database_url,
    pool_pre_ping=True,
    connect_args=_connect_args,
)

SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Clase padre de las 5 tablas definitivas de EVIDENS."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Entrega una sesión de base de datos asíncrona por petición HTTP."""
    async with SessionFactory() as session:
        yield session
