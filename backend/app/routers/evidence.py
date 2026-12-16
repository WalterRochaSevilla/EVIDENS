"""Router HTTP para recepción Multipart (agente) y consulta/descarga aislada por docente (JWT)."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.user import User
from app.schemas.evidence import EvidenceItemResponse, SessionEvidenceGroupResponse
from app.services import auth_service, evidence_service

router = APIRouter(prefix="/api/v1/evidence", tags=["Evidencias"])


@router.post("/upload/{station_token}", response_model=EvidenceItemResponse)
async def upload_student_evidence(
    station_token: str,
    desarrollo_json: str = Form(...),
    zip_file: UploadFile | None = File(default=None),
    pkt_file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
) -> EvidenceItemResponse:
    """Endpoint sin JWT usado por la aplicación portable al entregar evidencia."""
    return await evidence_service.upload_evidence_package(
        db, station_token, desarrollo_json, zip_file, pkt_file
    )


@router.get("", response_model=list[SessionEvidenceGroupResponse])
async def list_all_evidences(
    teacher: User = Depends(auth_service.get_current_teacher),
    db: AsyncSession = Depends(get_db),
) -> list[SessionEvidenceGroupResponse]:
    return await evidence_service.list_grouped_evidences(db, teacher.id)


@router.get("/{evidence_id}/download/{kind}")
async def download_evidence_file(
    evidence_id: int,
    kind: str,
    teacher: User = Depends(auth_service.get_current_teacher_flexible),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if kind in ("json", "txt"):
        contenido, filename, media_type = await evidence_service.resolve_text_download(
            db, evidence_id, kind, teacher.id
        )
        return Response(
            content=contenido,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    if kind in ("zip", "pkt", "video"):
        ruta, media_type = await evidence_service.resolve_binary_download(
            db, evidence_id, kind, teacher.id
        )
        return FileResponse(path=ruta, filename=ruta.name, media_type=media_type)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Tipo de descarga inválido. Use: zip, pkt, video, json o txt.",
    )
