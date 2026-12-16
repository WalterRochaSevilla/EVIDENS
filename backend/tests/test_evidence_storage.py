"""Pruebas unitarias para almacenamiento sin duplicación, extracción en caché y descargas json/txt/video."""

import asyncio
import json
import types
import zipfile
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.services import evidence_service, storage_service


def _crear_zip_evidencia(ruta_zip: Path) -> None:
    with zipfile.ZipFile(ruta_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("desarrollo_examen.json", '{"dispositivos":{"Router0":["enable"]}}')
        zf.writestr("trabajo/Rocha.pkt", b"PKT_BINARY_SAMPLE")
        zf.writestr("resumen_incidentes.mp4", b"\x00\x00\x00\x18ftypmp42FAKEVIDEO")


def test_storage_local_put_y_extraccion_cache_sin_duplicacion(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage_service, "_LOCAL_STORAGE_ROOT", tmp_path / "storage")
    monkeypatch.setattr(storage_service, "_CACHE_ROOT", tmp_path / "cache")
    monkeypatch.setattr(storage_service.settings, "storage_backend", "local")

    zip_origen = tmp_path / "entrega_Rocha.zip"
    _crear_zip_evidencia(zip_origen)
    clave = storage_service.put_bytes(
        "evidences/parcial_1/Rocha/entrega_Rocha.zip", zip_origen.read_bytes(), "application/zip"
    )
    assert storage_service.exists(clave) is True

    cache_dir = storage_service.get_evidence_cache_dir(77)
    zip_local = storage_service.ensure_local_file(clave, cache_dir / "entrega_Rocha.zip")
    assert zip_local is not None and zip_local.exists()

    video_extraido = evidence_service.extraer_desde_zip_a_cache(zip_local, cache_dir, "video")
    pkt_extraido = evidence_service.extraer_desde_zip_a_cache(zip_local, cache_dir, "pkt")

    assert video_extraido is not None and video_extraido.name == "resumen_incidentes.mp4"
    assert video_extraido.read_bytes().startswith(b"\x00\x00\x00\x18ftyp")
    assert pkt_extraido is not None and pkt_extraido.name == "Rocha.pkt"
    assert pkt_extraido.read_bytes() == b"PKT_BINARY_SAMPLE"


def test_descargas_al_vuelo_json_txt_y_video_en_cache(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(storage_service, "_LOCAL_STORAGE_ROOT", tmp_path / "storage")
    monkeypatch.setattr(storage_service, "_CACHE_ROOT", tmp_path / "cache")
    monkeypatch.setattr(storage_service.settings, "storage_backend", "local")

    zip_origen = tmp_path / "entrega_Ana.zip"
    _crear_zip_evidencia(zip_origen)
    clave_zip = storage_service.put_bytes(
        "evidences/parcial_1/Ana/entrega_Ana.zip", zip_origen.read_bytes(), "application/zip"
    )

    fake_session = types.SimpleNamespace(
        id=1,
        type="parcial",
        config={
            "teacher_id": 7,
            "station_observations": {
                "5": [{"hora": "17:02:00", "texto": "5 ptos menos por hablar", "docente": "Mgr. Redes"}]
            },
            "station_annulments": {"5": "Copia física confirmada"},
        },
    )
    fake_ev = types.SimpleNamespace(
        id=99,
        token_id=5,
        pkt_file_path=clave_zip,
        keylog={
            "metadata": {"fecha_entrega": "2026-12-14 17:00:00", "estado_sesion": "FINALIZADO"},
            "dispositivos": {"Router0 (R1)": ["enable", "configure terminal", "no shutdown"]},
            "video": {"archivo": "resumen_incidentes.mp4", "capitulos": [{"inicio_seg": 5.0, "motivo": "GEMINI"}]},
        },
        token_ref=types.SimpleNamespace(
            student=types.SimpleNamespace(name="Ana Perez"),
            session=fake_session,
        ),
    )

    async def _fake_get_by_id(_db, _eid):
        return fake_ev

    monkeypatch.setattr(evidence_service.evidence_repository, "get_by_id", _fake_get_by_id)

    raw_json, fn_json, mt_json = asyncio.run(evidence_service.resolve_text_download(None, 99, "json", 7))  # type: ignore[arg-type]
    assert fn_json == "desarrollo_Ana_Perez.json"
    assert mt_json == "application/json"
    parsed_json = json.loads(raw_json.decode("utf-8"))
    assert "Router0 (R1)" in parsed_json["dispositivos"]
    assert parsed_json["observaciones_docente"][0]["texto"] == "5 ptos menos por hablar"
    assert parsed_json["metadata"]["motivo_anulacion"] == "Copia física confirmada"

    raw_txt, fn_txt, mt_txt = asyncio.run(evidence_service.resolve_text_download(None, 99, "txt", 7))  # type: ignore[arg-type]
    assert fn_txt == "comandos_Ana_Perez.txt"
    assert "text/plain" in mt_txt
    texto = raw_txt.decode("utf-8")
    assert "[Router0 (R1)]" in texto and "configure terminal" in texto
    assert "5 ptos menos por hablar" in texto
    assert "Copia física confirmada" in texto

    # Otro docente no puede descargar evidencias ajenas
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(evidence_service.resolve_text_download(None, 99, "json", 88))  # type: ignore[arg-type]
    assert exc_info.value.status_code == 403

    ruta_video, mt_video = asyncio.run(evidence_service.resolve_binary_download(None, 99, "video", 7))  # type: ignore[arg-type]
    assert mt_video == "video/mp4"
    assert ruta_video.name == "resumen_incidentes.mp4"
    assert ruta_video.exists()

    # Segunda llamada sirve directamente desde caché temporal
    ruta_video_2, _ = asyncio.run(evidence_service.resolve_binary_download(None, 99, "video", 7))  # type: ignore[arg-type]
    assert ruta_video_2 == ruta_video
    assert storage_service.carpeta_tipo_examen("parcial_1") == "parciales"
    assert storage_service.carpeta_tipo_examen("recuperatorio") == "recuperatorios"
    assert storage_service.carpeta_tipo_examen("final") == "finales"
