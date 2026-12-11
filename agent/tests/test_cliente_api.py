"""Pruebas unitarias para validación real de token y control remoto en cliente_api."""

import io
import json
import urllib.error
from typing import Any

from core import cliente_api


class _FakeResponse:
    def __init__(self, status: int, body: dict[str, Any]) -> None:
        self.status = status
        self._raw = json.dumps(body).encode("utf-8")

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
