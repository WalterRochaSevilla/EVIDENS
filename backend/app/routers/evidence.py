"""Router HTTP para recepción Multipart, consulta en vivo y descarga de evidencias."""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.evidence import EvidenceItemResponse, SessionEvidenceGroupResponse
from app.services import evidence_service

router = APIRouter(prefix="/api/v1/evidence", tags=["Evidencias"])


@router.post("/upload/{station_token}", response_model=EvidenceItemResponse)
async def upload_student_evidence(
    station_token: str,
    desarrollo_json: str = Form(...),
    zip_file: UploadFile | None = File(default=None),
    pkt_file: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
) -> EvidenceItemResponse:
    return await evidence_service.upload_evidence_package(
        db, station_token, desarrollo_json, zip_file, pkt_file
    )


@router.get("", response_model=list[SessionEvidenceGroupResponse])
async def list_all_evidences(
    db: AsyncSession = Depends(get_db),
) -> list[SessionEvidenceGroupResponse]:
    return await evidence_service.list_grouped_evidences(db)


@router.get("/{evidence_id}/download/{kind}")
async def download_evidence_file(
    evidence_id: int,
    kind: str,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    ruta = await evidence_service.resolve_download_file(db, evidence_id, kind)
    return FileResponse(path=ruta, filename=ruta.name, media_type="application/octet-stream")
