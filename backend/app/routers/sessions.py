"""Router HTTP para gestión de sesiones de examen (aisladas por docente JWT)."""

from urllib.parse import quote

from fastapi import APIRouter, Body, Depends, File, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.schemas.evidence import (
    AnnulStationRequest,
    ObservationCreateRequest,
    ObservationItem,
    TimeAdjustRequest,
)
from app.schemas.session import (
    ExamSessionCreate,
    ExamSessionResponse,
    StationSummaryResponse,
)
from app.services import auth_service, session_files_service, session_service, token_service

router = APIRouter(prefix="/api/v1/sessions", tags=["Sesiones"])


@router.post("", response_model=ExamSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_exam_session(
    payload: ExamSessionCreate,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> ExamSessionResponse:
    return await session_service.create_session(db, payload, teacher)


@router.get("/active", response_model=ExamSessionResponse | None)
async def get_active_exam_session(
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> ExamSessionResponse | None:
    return await session_service.get_active_session(db, teacher.id)


@router.get("/finished", response_model=list[ExamSessionResponse])
async def list_finished_exam_sessions(
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> list[ExamSessionResponse]:
    return await session_service.list_finished_sessions(db, teacher.id)


@router.post("/{session_id}/finish", response_model=ExamSessionResponse)
async def finish_exam_session(
    session_id: int,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> ExamSessionResponse:
    return await session_service.finish_session(db, session_id, teacher.id)


@router.post("/{session_id}/files")
async def upload_session_files(
    session_id: int,
    instructions_file: UploadFile | None = File(default=None),
    topology_file: UploadFile | None = File(default=None),
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | None]:
    return await session_files_service.save_session_files(
        db, session_id, instructions_file, topology_file, teacher.id
    )


@router.get("/{session_id}/files/{kind}")
async def download_session_file(
    session_id: int, kind: str, db: AsyncSession = Depends(get_db)
) -> FileResponse:
    """Endpoint público para que la aplicación portable descargue instrucciones/topología."""
    ruta, nombre_publico, media_type = await session_files_service.resolve_session_file(db, session_id, kind)
    return FileResponse(
        path=ruta,
        filename=nombre_publico,
        media_type=media_type,
        headers={"X-Filename": quote(nombre_publico, safe=" ._-()")},
    )


@router.get("/{session_id}/stations", response_model=list[StationSummaryResponse])
async def list_stations(
    session_id: int,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> list[StationSummaryResponse]:
    return await token_service.list_session_stations(db, session_id, teacher.id)


@router.post("/stations/{token_id}/enable", response_model=StationSummaryResponse)
async def enable_student_station(
    token_id: int,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> StationSummaryResponse:
    return await token_service.enable_station(db, token_id, teacher.id)


@router.post("/{session_id}/adjust-time", response_model=ExamSessionResponse)
async def adjust_exam_session_time(
    session_id: int,
    payload: TimeAdjustRequest,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> ExamSessionResponse:
    return await session_service.adjust_session_time(db, session_id, payload.delta_minutes, teacher.id)


@router.post("/stations/{token_id}/adjust-time", response_model=StationSummaryResponse)
async def adjust_student_station_time(
    token_id: int,
    payload: TimeAdjustRequest,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> StationSummaryResponse:
    return await token_service.adjust_station_time(db, token_id, payload.delta_minutes, teacher.id)


@router.post("/stations/{token_id}/finish", response_model=StationSummaryResponse)
async def finish_student_station(
    token_id: int,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> StationSummaryResponse:
    return await token_service.send_station_action(db, token_id, "FINALIZADO_POR_DOCENTE", teacher.id)


@router.post("/stations/{token_id}/annul", response_model=StationSummaryResponse)
async def annul_student_station(
    token_id: int,
    payload: AnnulStationRequest | None = Body(default=None),
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> StationSummaryResponse:
    motivo = payload.motivo if payload else ""
    return await token_service.send_station_action(
        db, token_id, "ANULADO_POR_DOCENTE", teacher.id, motivo=motivo
    )


@router.post("/stations/{token_id}/observations", response_model=StationSummaryResponse)
async def create_station_observation(
    token_id: int,
    payload: ObservationCreateRequest,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> StationSummaryResponse:
    return await token_service.add_station_observation(db, token_id, payload.texto, teacher)


@router.get("/stations/{token_id}/observations", response_model=list[ObservationItem])
async def list_station_observations(
    token_id: int,
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> list[ObservationItem]:
    return await token_service.list_station_observations(db, token_id, teacher.id)
