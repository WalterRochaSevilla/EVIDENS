"""Router HTTP para gestión de sesiones de examen (protegido con JWT docente salvo descarga agente)."""

from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.evidence import TimeAdjustRequest
from app.schemas.session import (
    ExamSessionCreate,
    ExamSessionResponse,
    StationSummaryResponse,
)
from app.services import auth_service, session_files_service, session_service, token_service

router = APIRouter(prefix="/api/v1/sessions", tags=["Sesiones"])
_DOCENTE = Depends(auth_service.get_current_teacher)


@router.post("", response_model=ExamSessionResponse, status_code=status.HTTP_201_CREATED, dependencies=[_DOCENTE])
async def create_exam_session(
    payload: ExamSessionCreate, db: AsyncSession = Depends(get_db)
) -> ExamSessionResponse:
    return await session_service.create_session(db, payload)


@router.get("/active", response_model=ExamSessionResponse | None, dependencies=[_DOCENTE])
async def get_active_exam_session(
    db: AsyncSession = Depends(get_db),
) -> ExamSessionResponse | None:
    return await session_service.get_active_session(db)


@router.get("/finished", response_model=list[ExamSessionResponse], dependencies=[_DOCENTE])
async def list_finished_exam_sessions(
    db: AsyncSession = Depends(get_db),
) -> list[ExamSessionResponse]:
    return await session_service.list_finished_sessions(db)


@router.post("/{session_id}/finish", response_model=ExamSessionResponse, dependencies=[_DOCENTE])
async def finish_exam_session(
    session_id: int, db: AsyncSession = Depends(get_db)
) -> ExamSessionResponse:
    return await session_service.finish_session(db, session_id)


@router.post("/{session_id}/files", dependencies=[_DOCENTE])
async def upload_session_files(
    session_id: int,
    instructions_file: UploadFile | None = File(default=None),
    topology_file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str | None]:
    return await session_files_service.save_session_files(
        db, session_id, instructions_file, topology_file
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


@router.get("/{session_id}/stations", response_model=list[StationSummaryResponse], dependencies=[_DOCENTE])
async def list_stations(
    session_id: int, db: AsyncSession = Depends(get_db)
) -> list[StationSummaryResponse]:
    return await token_service.list_session_stations(db, session_id)


@router.post("/stations/{token_id}/enable", response_model=StationSummaryResponse, dependencies=[_DOCENTE])
async def enable_student_station(
    token_id: int, db: AsyncSession = Depends(get_db)
) -> StationSummaryResponse:
    return await token_service.enable_station(db, token_id)


@router.post("/{session_id}/adjust-time", response_model=ExamSessionResponse, dependencies=[_DOCENTE])
async def adjust_exam_session_time(
    session_id: int, payload: TimeAdjustRequest, db: AsyncSession = Depends(get_db)
) -> ExamSessionResponse:
    return await session_service.adjust_session_time(db, session_id, payload.delta_minutes)


@router.post("/stations/{token_id}/adjust-time", response_model=StationSummaryResponse, dependencies=[_DOCENTE])
async def adjust_student_station_time(
    token_id: int, payload: TimeAdjustRequest, db: AsyncSession = Depends(get_db)
) -> StationSummaryResponse:
    return await token_service.adjust_station_time(db, token_id, payload.delta_minutes)


@router.post("/stations/{token_id}/finish", response_model=StationSummaryResponse, dependencies=[_DOCENTE])
async def finish_student_station(
    token_id: int, db: AsyncSession = Depends(get_db)
) -> StationSummaryResponse:
    return await token_service.send_station_action(db, token_id, "FINALIZADO_POR_DOCENTE")


@router.post("/stations/{token_id}/annul", response_model=StationSummaryResponse, dependencies=[_DOCENTE])
async def annul_student_station(
    token_id: int, db: AsyncSession = Depends(get_db)
) -> StationSummaryResponse:
    return await token_service.send_station_action(db, token_id, "ANULADO_POR_DOCENTE")
