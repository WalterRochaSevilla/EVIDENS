"""Cliente HTTP ligero del agente portable para validar token y consultar control remoto."""

import json
import urllib.error
import urllib.request
from typing import Any

from core.configuracion import DEFAULT_SERVER_URL


def _extraer_detalle_error(exc: urllib.error.HTTPError) -> str:
    try:
        datos = json.loads(exc.read().decode("utf-8"))
        return str(datos.get("detail", f"Acceso denegado (HTTP {exc.code})."))
    except Exception:
        return f"Acceso denegado (HTTP {exc.code})."


def validar_token_en_servidor(
    nombre: str, token: str, mac: str
) -> tuple[dict[str, Any] | None, str]:
    """Valida contra el backend que exista una sesión activa y que el token corresponda a ella."""
    url = f"{DEFAULT_SERVER_URL.rstrip('/')}/api/v1/tokens/validate"
    cuerpo = json.dumps(
        {"token": token.strip(), "student_name": nombre.strip(), "station_mac": mac}
    ).encode("utf-8")
    req = urllib.request.Request(
        url, data=cuerpo, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        return None, _extraer_detalle_error(exc)
    except Exception:
        return None, f"No se pudo conectar con el servidor EVIDENS ({DEFAULT_SERVER_URL})."
    return None, "Respuesta inesperada del servidor."


def consultar_orden_servidor(token: str, mac: str) -> dict[str, Any] | None:
    """Consulta si el docente habilitó la estación o envió una orden remota."""
    if not token:
        return None
    url = f"{DEFAULT_SERVER_URL.rstrip('/')}/api/v1/tokens/control/{token}?mac={mac}"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    return None
