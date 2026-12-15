"""Punto de entrada FastAPI del backend EVIDENS."""

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.routers import auth, evidence, monitor_ws, sessions, tokens

app = FastAPI(
    title=f"{settings.app_name} API",
    version="0.3.0",
    description="API de recopilación y organización de evidencias — Redes de Computadoras I (UCB).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(sessions.router)
app.include_router(tokens.router)
app.include_router(evidence.router)
app.include_router(monitor_ws.router)


@app.get("/ping", tags=["Sistema"])
async def ping() -> dict[str, str]:
    """Keep-alive ligero sin tocar PostgreSQL (evita consumir horas de cómputo en Neon)."""
    return {"status": "alive"}


@app.get("/health", tags=["Sistema"])
async def health_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    """Verifica el estado del servicio y la conectividad activa con PostgreSQL."""
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Base de datos no disponible: {exc}",
        ) from exc
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
        "database": "connected",
    }
