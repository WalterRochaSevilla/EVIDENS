"""Pruebas unitarias para validación real de token y control remoto en cliente_api."""

import io
import json
import urllib.error
import zipfile
from typing import Any

from core import cliente_api, cliente_ws, configuracion, instrucciones


class _FakeResponse:
    def __init__(self, status: int, body: dict[str, Any] | bytes, headers: dict[str, str] | None = None) -> None:
        self.status = status
        self._raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.headers = headers or {}

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def test_validar_token_exitoso_devuelve_sesion_y_vlsm(monkeypatch) -> None:
    payload = {
        "valid": True,
        "session_id": 1,
        "session_name": "1er Parcial - Sem I-2027",
        "student_name": "Walter Rocha",
        "station_token": "ABC1234567",
        "vlsm_group": "Grupo 1",
        "vlsm_content": "GRUPO 1\n192.168.10.0/24",
        "duration_minutes": 90,
        "enabled": False,
    }
    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", lambda req, timeout=4.0: _FakeResponse(200, payload))

    datos, error = cliente_api.validar_token_en_servidor("Walter Rocha", "RED1-7K4M", "AA:BB:CC:DD:EE:FF")
    assert error == ""
    assert datos is not None
    assert datos["vlsm_group"] == "Grupo 1"
    assert datos["station_token"] == "ABC1234567"


def test_validar_token_sin_sesion_activa_bloquea_acceso(monkeypatch) -> None:
    err_body = io.BytesIO(json.dumps({"detail": "No existe una sesión de examen activa en este momento."}).encode("utf-8"))
    http_err = urllib.error.HTTPError("http://localhost:8000", 404, "Not Found", {}, err_body)

    def _raise_404(req, timeout=4.0):
        raise http_err

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _raise_404)
    datos, error = cliente_api.validar_token_en_servidor("Walter Rocha", "CUALQUIERA", "AA:BB:CC:DD:EE:FF")
    assert datos is None
    assert "sesión de examen activa" in error


def test_validar_token_incorrecto_devuelve_403(monkeypatch) -> None:
    err_body = io.BytesIO(json.dumps({"detail": "El código de acceso no corresponde a la sesión de examen activa."}).encode("utf-8"))
    http_err = urllib.error.HTTPError("http://localhost:8000", 403, "Forbidden", {}, err_body)

    def _raise_403(req, timeout=4.0):
        raise http_err

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _raise_403)
    datos, error = cliente_api.validar_token_en_servidor("Walter Rocha", "INVALIDO", "AA:BB:CC:DD:EE:FF")
    assert datos is None
    assert "no corresponde" in error


def test_validar_token_servidor_caido_no_crashea(monkeypatch) -> None:
    def _raise_conn(req, timeout=4.0):
        raise OSError("Connection refused")

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _raise_conn)
    datos, error = cliente_api.validar_token_en_servidor("Walter Rocha", "RED1-7K4M", "AA:BB:CC:DD:EE:FF")
    assert datos is None
    assert "No se pudo conectar" in error


def test_consultar_orden_servidor_habilitacion(monkeypatch) -> None:
    assert cliente_api.consultar_orden_servidor("", "AA:BB") is None
    monkeypatch.setattr(
        cliente_api.urllib.request,
        "urlopen",
        lambda req, timeout=0.6: _FakeResponse(200, {"habilitado": True, "duracion_segundos": 5400, "accion": ""}),
    )
    orden = cliente_api.consultar_orden_servidor("ABC1234567", "AA:BB")
    assert orden is not None and orden["habilitado"] is True


def test_subir_evidencia_multipart_construye_y_envia(tmp_path, monkeypatch) -> None:
    ruta_json = tmp_path / "desarrollo_examen.json"
    ruta_zip = tmp_path / "entrega.zip"
    ruta_json.write_text('{"dispositivos":{"Router0":["enable"]}}', encoding="utf-8")
    ruta_zip.write_bytes(b"PK_ZIP_BYTES")

    capturado: dict[str, Any] = {}

    def _fake_open(req, timeout=20.0):
        capturado["url"] = req.full_url
        capturado["ct"] = req.get_header("Content-type")
        capturado["body"] = req.data
        return _FakeResponse(200, {"id": 1})

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _fake_open)
    ok, msg = cliente_api.subir_evidencia_multipart("ABC1234567", ruta_json, ruta_zip)
    assert ok is True
    assert "verificada" in msg
    assert "/api/v1/evidence/upload/ABC1234567" in capturado["url"]
    assert "multipart/form-data" in capturado["ct"]
    assert b"PK_ZIP_BYTES" in capturado["body"]


def test_obtener_url_servidor_desde_evidens_config_json(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(configuracion, "obtener_directorio_ejecutable", lambda: tmp_path)
    monkeypatch.setattr(configuracion, "_url_servidor_activa", None)
    assert configuracion.obtener_url_servidor() == "https://evidens-api.onrender.com"

    (tmp_path / "evidens_config.json").write_text(
        json.dumps({"server_url": "http://192.168.10.50:8000/"}), encoding="utf-8"
    )
    assert configuracion.obtener_url_servidor() == "http://192.168.10.50:8000"
    assert configuracion.guardar_url_servidor("192.168.10.99:8000") == "http://192.168.10.99:8000"
    assert configuracion.obtener_url_servidor() == "http://192.168.10.99:8000"


def test_resolver_servidor_inicial_render_y_fallback_lan(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(configuracion, "obtener_directorio_ejecutable", lambda: tmp_path)
    monkeypatch.setattr(configuracion, "_url_servidor_activa", None)

    # 1. Render responde a /ping -> entra directo con Render
    monkeypatch.setattr(
        cliente_api.urllib.request,
        "urlopen",
        lambda req, timeout=10.0: _FakeResponse(200, {"status": "alive"}),
    )
    url1, ok1 = cliente_api.resolver_servidor_inicial(timeout_render=1.0, timeout_lan=1.0)
    assert ok1 is True and url1 == "https://evidens-api.onrender.com"

    # 2. Render cae, pero la última IP LAN guardada responde -> usa LAN
    (tmp_path / "evidens_config.json").write_text(
        json.dumps({"server_url": "http://192.168.1.50:8000"}), encoding="utf-8"
    )
    monkeypatch.setattr(configuracion, "_url_servidor_activa", None)

    def _solo_lan(req, timeout=10.0):
        if "192.168.1.50" in req.full_url:
            return _FakeResponse(200, {"status": "alive"})
        raise OSError("Sin internet")

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _solo_lan)
    url2, ok2 = cliente_api.resolver_servidor_inicial(timeout_render=1.0, timeout_lan=1.0)
    assert ok2 is True and url2 == "http://192.168.1.50:8000"

    # 3. Ni Render ni LAN responden -> dispara diálogo de fallback (ok=False)
    monkeypatch.setattr(configuracion, "_url_servidor_activa", None)
    monkeypatch.setattr(
        cliente_api.urllib.request,
        "urlopen",
        lambda req, timeout=10.0: (_ for _ in ()).throw(OSError("Sin red")),
    )
    _url3, ok3 = cliente_api.resolver_servidor_inicial(timeout_render=1.0, timeout_lan=1.0)
    assert ok3 is False


def test_descargar_archivo_sesion_ok_y_404(tmp_path, monkeypatch) -> None:
    def _fake_ok(req, timeout=15.0):
        return _FakeResponse(
            200,
            b"CONTENIDO_DOCX",
            headers={"Content-Disposition": 'attachment; filename="Guia_Parcial1.docx"'},
        )

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _fake_ok)
    ruta_inst = cliente_api.descargar_archivo_sesion(5, "instructions", tmp_path)
    assert ruta_inst is not None and ruta_inst.name == "Guia_Parcial1.docx"
    assert ruta_inst.read_bytes() == b"CONTENIDO_DOCX"

    ruta_pkt = cliente_api.descargar_archivo_sesion(5, "topology", tmp_path, nombre_forzado="Rocha.pkt")
    assert ruta_pkt is not None and ruta_pkt.name == "Rocha.pkt"

    def _fake_404(req, timeout=15.0):
        raise urllib.error.HTTPError("http://localhost:8000", 404, "Not Found", {}, io.BytesIO(b""))

    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _fake_404)
    assert cliente_api.descargar_archivo_sesion(5, "topology", tmp_path) is None


def test_subir_evidencia_multipart_reintenta_3_veces_con_pausas(tmp_path, monkeypatch) -> None:
    ruta_json = tmp_path / "desarrollo_examen.json"
    ruta_json.write_text('{"dispositivos":{}}', encoding="utf-8")
    pausas_registradas: list[float] = []
    intentos = {"n": 0}

    def _fake_sleep(seg: float) -> None:
        pausas_registradas.append(seg)

    def _flaky_open(req, timeout=20.0):
        intentos["n"] += 1
        if intentos["n"] < 3:
            raise OSError("Red temporalmente caída")
        return _FakeResponse(200, {"id": 9})

    monkeypatch.setattr(cliente_api.time, "sleep", _fake_sleep)
    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", _flaky_open)

    ok, _msg = cliente_api.subir_evidencia_multipart("TOK123", ruta_json)
    assert ok is True
    assert intentos["n"] == 3
    assert pausas_registradas == [2.0, 4.0]

    # Si los 3 intentos fallan, conserva copia local y devuelve False
    monkeypatch.setattr(cliente_api.urllib.request, "urlopen", lambda req, timeout=20.0: (_ for _ in ()).throw(OSError("Sin red")))
    ok2, msg2 = cliente_api.subir_evidencia_multipart("TOK123", ruta_json, pausas=(0.0, 0.0))
    assert ok2 is False
    assert "3 intentos" in msg2
    assert ruta_json.exists()


def test_construir_url_ws_estacion_http_y_https(monkeypatch) -> None:
    monkeypatch.setattr(cliente_ws, "obtener_url_servidor", lambda: "http://localhost:8000")
    assert cliente_ws.construir_url_ws_estacion("TOK1") == "ws://localhost:8000/ws/monitor/station/TOK1"

    monkeypatch.setattr(cliente_ws, "obtener_url_servidor", lambda: "https://evidens-api.onrender.com")
    assert (
        cliente_ws.construir_url_ws_estacion("TOK1")
        == "wss://evidens-api.onrender.com/ws/monitor/station/TOK1"
    )


def _crear_docx_minimo(ruta) -> None:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>Instrucciones Parcial Redes I</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(ruta, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc)


def test_descargar_y_preparar_instrucciones_docx_rfc5987_y_pdf(tmp_path, monkeypatch) -> None:
    # RFC 5987 con acentos debe preservar .docx (no caer en instrucciones.pdf)
    nombre_rfc = cliente_api._extraer_nombre_descarga(
        {"Content-Disposition": "attachment; filename*=utf-8''Evaluaci%C3%B3n%20I.%202.docx"},
        "instrucciones.pdf",
    )
    assert nombre_rfc.endswith(".docx")

    ruta_docx = tmp_path / "Evaluacion_1.docx"
    _crear_docx_minimo(ruta_docx)
    salida_html = instrucciones.preparar_archivo_instrucciones(ruta_docx, tmp_path)
    assert salida_html.name == "instrucciones.html"
    assert salida_html.exists()
    assert "Instrucciones Parcial Redes I" in salida_html.read_text(encoding="utf-8")

    ruta_pdf = tmp_path / "Guia_Examen.pdf"
    ruta_pdf.write_bytes(b"%PDF-1.4")
    salida_pdf = instrucciones.preparar_archivo_instrucciones(ruta_pdf, tmp_path)
    assert salida_pdf.name == "instrucciones.pdf"
    assert salida_pdf.exists()
