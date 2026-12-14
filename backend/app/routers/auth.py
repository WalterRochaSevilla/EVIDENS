"""Router HTTP de autenticación docente (login JWT y perfil activo)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, LoginResponse, TeacherInfoResponse
from app.services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


@router.post("/login", response_model=LoginResponse)
async def teacher_login(
    payload: LoginRequest, db: AsyncSession = Depends(get_db)
) -> LoginResponse:
    return await auth_service.authenticate_teacher(db, payload)


@router.get("/me", response_model=TeacherInfoResponse)
async def get_authenticated_teacher(
    teacher: User = Depends(auth_service.get_current_teacher),
) -> TeacherInfoResponse:
    return TeacherInfoResponse(
        id=teacher.id, name=teacher.name, email=teacher.email, role=teacher.role
    )
