"""Router HTTP para validación de token del cliente portable y control de estación."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.session import (
    StationControlResponse,
    TokenValidateRequest,
    TokenValidateResponse,
)
from app.services import token_service

router = APIRouter(prefix="/api/v1/tokens", tags=["Tokens y Control"])


@router.post("/validate", response_model=TokenValidateResponse)
async def validate_token(
    payload: TokenValidateRequest, db: AsyncSession = Depends(get_db)
) -> TokenValidateResponse:
    return await token_service.validate_student_token(db, payload)


@router.get("/control/{station_token}", response_model=StationControlResponse)
async def get_station_control(
    station_token: str, db: AsyncSession = Depends(get_db)
) -> StationControlResponse:
    return await token_service.get_station_control(db, station_token)
