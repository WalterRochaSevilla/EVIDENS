"""Pruebas unitarias para configuracion, recuperacion, firma SHA-256, exportador_txt y video."""

import hashlib
import json
import zipfile
from pathlib import Path

from capture.buffer_video import BufferCircularVideo, FFMPEG_EXE
from core import configuracion, recuperacion


def test_verificar_pin_docente_hash_y_env(monkeypatch) -> None:
    monkeypatch.delenv("EVIDENS_PIN_DOCENTE", raising=False)
    assert configuracion.verificar_pin_docente("2026") is True
    assert configuracion.verificar_pin_docente("0000") is False

    monkeypatch.setenv("EVIDENS_PIN_DOCENTE", "CLAVE99")
    assert configuracion.verificar_pin_docente("CLAVE99") is True
    assert configuracion.verificar_pin_docente("2026") is False


def test_preparar_carpetas_con_plantilla_pkt_sin_token(tmp_path: Path, monkeypatch) -> None:
    plantilla = tmp_path / "plantilla_vacia.pkt"
    plantilla.write_bytes(b"PKT_PLANTILLA_BASE")
    base = tmp_path / "EVIDENS_Evidencias"

    monkeypatch.setattr(recuperacion, "obtener_directorio_base_evidencias", lambda: base)
    monkeypatch.setattr(recuperacion, "obtener_ruta_plantilla_pkt", lambda: plantilla)

    carpeta, trabajo, ruta_pkt = recuperacion.preparar_carpetas_estudiante("Walter Rocha")
    assert carpeta.name == "Walter_Rocha"
    assert trabajo.exists()
    assert ruta_pkt == trabajo / "Walter_Rocha.pkt"
    assert ruta_pkt.read_bytes() == b"PKT_PLANTILLA_BASE"


def test_checkpoint_sesion_y_recuperacion(tmp_path: Path, monkeypatch) -> None:
    sesion_file = tmp_path / "sesion_en_curso.json"
    monkeypatch.setattr(recuperacion, "obtener_archivo_sesion_activa", lambda: sesion_file)

    assert recuperacion.cargar_sesion_interrumpida() is None
    recuperacion.guardar_checkpoint_estado({"estado": "EN_CURSO", "estudiante": "Ana", "hora_fin": 9999.0})
    recuperada = recuperacion.cargar_sesion_interrumpida()
    assert recuperada is not None and recuperada["estudiante"] == "Ana"

    recuperacion.limpiar_marca_sesion_activa()
    assert recuperacion.cargar_sesion_interrumpida() is None


def test_consolidacion_firma_sha256_txt_mp4_y_zip(tmp_path: Path) -> None:
    carpeta = tmp_path / "Walter_Rocha"
    trabajo = carpeta / "trabajo"
    trabajo.mkdir(parents=True)
    pkt = trabajo / "Walter_Rocha.pkt"
    pkt.write_bytes(b"DATOS_PKT_EXAMEN")

    recuperacion.anexar_eventos_jsonl(
        carpeta,
        [
            {"timestamp": 100.0 + i * 0.1, "ventana": "Router0", "es_packet_tracer": True, "tecla": t}
            for i, t in enumerate(list("hos R1") + ["[enter]"] + list("int r g0/1-2") + ["[enter]"])
        ],
    )

    buf = BufferCircularVideo(max_cuadros=3)
    buf.capturar_cuadro()
    clip = buf.volcar_clip(carpeta / "clips", "GEMINI")
    assert clip is not None

    ventanas = [{"timestamp": 98.0, "hora": "10:00:00", "ventana": "Router0", "proceso": "packettracer.exe", "duracion_seg": 20}]
    alertas = [{"timestamp": 99.0, "hora": "10:00:01", "termino_detectado": "GEMINI", "ventana": "Gemini - Brave", "proceso": "brave.exe", "clip_evidencia": clip}]

    resumen = recuperacion.consolidar_y_empaquetar_entrega(
        carpeta, "Walter Rocha", "TOK99", "F8:5E:A0:64:0F:46", "FINALIZADO_POR_DOCENTE",
        alertas, ventanas, buf.clips_generados, [], ["trabajo\\Walter_Rocha.pkt"],
    )
    assert "Walter Rocha" in resumen
    assert not (carpeta / "bitacora_comandos.jsonl").exists()

    json_path = carpeta / "desarrollo_examen.json"
    datos = json.loads(json_path.read_text(encoding="utf-8"))
    integridad = datos.pop("integridad")
    recalculado = hashlib.sha256(json.dumps(datos, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    assert integridad["sha256_json"] == recalculado
    assert integridad["sha256_pkt"] == hashlib.sha256(b"DATOS_PKT_EXAMEN").hexdigest()

    assert (carpeta / "cronologia_completa.txt").exists()
    assert (carpeta / "comandos_por_dispositivo.txt").exists()
    assert "Router0 (R1)" in (carpeta / "comandos_por_dispositivo.txt").read_text(encoding="utf-8")

    zip_path = carpeta / "entrega_Walter_Rocha.zip"
    with zipfile.ZipFile(zip_path) as zf:
        nombres = set(zf.namelist())
    assert {"desarrollo_examen.json", "cronologia_completa.txt", "comandos_por_dispositivo.txt"}.issubset(nombres)
    if FFMPEG_EXE:
        assert "resumen_incidentes.mp4" in nombres
        assert integridad["sha256_video"] != ""
