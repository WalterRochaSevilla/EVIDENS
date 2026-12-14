"""Cliente HTTP del agente portable: token, archivos de sesión, alertas, control y subida."""

import json
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable

from core.configuracion import obtener_url_servidor

_FILENAME_HEADER_RE = re.compile(r'filename="?([^";\r\n]+)"?', re.IGNORECASE)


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
    base_url = obtener_url_servidor()
    url = f"{base_url}/api/v1/tokens/validate"
    cuerpo = json.dumps(
        {"token": token.strip(), "student_name": nombre.strip(), "station_mac": mac}
    ).encode("utf-8")
    req = urllib.request.Request(
        url, data=cuerpo, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as exc:
        return None, _extraer_detalle_error(exc)
    except Exception:
        return None, f"No se pudo conectar con el servidor EVIDENS ({base_url})."
    return None, "Respuesta inesperada del servidor."


def validar_token_asincrono(
    nombre: str, token: str, mac: str,
    on_result: Callable[[dict[str, Any] | None, str], None],
) -> None:
    """Valida el token en segundo plano para mantener la interfaz de Tkinter fluida."""
    threading.Thread(
        target=lambda: on_result(*validar_token_en_servidor(nombre, token, mac)), daemon=True
    ).start()


def consultar_orden_servidor(token: str, mac: str) -> dict[str, Any] | None:
    """Consulta si el docente habilitó la estación o envió una orden remota."""
    if not token:
        return None
    url = f"{obtener_url_servidor()}/api/v1/tokens/control/{token}?mac={mac}"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=4.5) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    return None


def consultar_orden_asincrona(
    token: str, mac: str, on_result: Callable[[dict[str, Any] | None], None]
) -> None:
    """Ejecuta la consulta de control remoto en un hilo daemon sin congelar Tkinter."""
    threading.Thread(
        target=lambda: on_result(consultar_orden_servidor(token, mac)), daemon=True
    ).start()


def _extraer_nombre_descarga(headers: Any, fallback: str) -> str:
    disposicion = str(headers.get("Content-Disposition", "")) if headers else ""
    coincidencia = _FILENAME_HEADER_RE.search(disposicion)
    nombre = Path(coincidencia.group(1)).name if coincidencia else fallback
    limpio = re.sub(r"[^A-Za-z0-9._\- áéíóúÁÉÍÓÚñÑ()]", "", nombre).strip()
    return limpio or fallback


def descargar_archivo_sesion(
    session_id: int,
    kind: str,
    carpeta_destino: Path,
    nombre_forzado: str | None = None,
) -> Path | None:
    """Descarga instructions (.docx/.pdf) o topology (.pkt) de la sesión activa."""
    if session_id <= 0 or kind not in ("instructions", "topology"):
        return None
    url = f"{obtener_url_servidor()}/api/v1/sessions/{session_id}/files/{kind}"
    fallback = "topologia.pkt" if kind == "topology" else "instrucciones.pdf"
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            if resp.status != 200:
                return None
            contenido = resp.read()
            nombre_final = nombre_forzado or _extraer_nombre_descarga(resp.headers, fallback)
            carpeta_destino.mkdir(parents=True, exist_ok=True)
            destino = carpeta_destino / nombre_final
            destino.write_bytes(contenido)
            return destino
    except Exception:
        return None


def enviar_alerta_asincrona(token: str, alerta: dict[str, Any]) -> None:
    """Envía en tiempo real una alerta registrada hacia el Monitor Docente."""
    if not token:
        return
    url = f"{obtener_url_servidor()}/api/v1/tokens/alerts/{token}"
    payload = {
        "hora": str(alerta.get("hora", "")),
        "motivo": str(alerta.get("termino_detectado", "ALERTA")),
        "ventana": str(alerta.get("ventana", ""))[:200],
        "proceso": str(alerta.get("proceso", ""))[:80],
        "clip": str(alerta.get("clip_evidencia", "")),
    }

    def _worker() -> None:
        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url, data=data, headers={"Content-Type": "application/json"}, method="POST"
            )
            with urllib.request.urlopen(req, timeout=4.0):
                pass
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def _construir_multipart(
    campos: dict[str, str], archivos: list[tuple[str, str, bytes]]
) -> tuple[bytes, str]:
    boundary = f"----EvidensBoundary{uuid.uuid4().hex}"
    partes: list[bytes] = []
    for nombre, valor in campos.items():
        partes.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{nombre}\"\r\n\r\n{valor}\r\n".encode("utf-8")
        )
    for campo, filename, contenido in archivos:
        cab = (
            f"--{boundary}\r\n"
            f"Content-Disposition: form-data; name=\"{campo}\"; filename=\"{filename}\"\r\n"
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8")
        partes.append(cab + contenido + b"\r\n")
    partes.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={boundary}"


def _intentar_envio_multipart(url: str, body: bytes, content_type: str) -> tuple[bool, str]:
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": content_type}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=20.0) as resp:
            if resp.status == 200:
                return True, "Evidencia subida y verificada en el servidor EVIDENS."
        return False, "Respuesta inesperada del servidor."
    except Exception as exc:
        return False, str(exc)


def subir_evidencia_multipart(
    token: str,
    ruta_json: Path,
    ruta_zip: Path | None = None,
    ruta_pkt: Path | None = None,
    pausas: tuple[float, ...] = (2.0, 4.0),
) -> tuple[bool, str]:
    """Sube el paquete consolidado con hasta 3 intentos y pausas progresivas (2 s, 4 s)."""
    if not token or not ruta_json.exists():
        return False, "Sin datos locales para sincronizar."
    url = f"{obtener_url_servidor()}/api/v1/evidence/upload/{token}"
    archivos: list[tuple[str, str, bytes]] = []
    if ruta_zip and ruta_zip.exists():
        archivos.append(("zip_file", ruta_zip.name, ruta_zip.read_bytes()))
    if ruta_pkt and ruta_pkt.exists():
        archivos.append(("pkt_file", ruta_pkt.name, ruta_pkt.read_bytes()))

    body, content_type = _construir_multipart(
        {"desarrollo_json": ruta_json.read_text(encoding="utf-8")}, archivos
    )
    ultimo_error = ""
    total_intentos = len(pausas) + 1
    for intento in range(total_intentos):
        ok, detalle = _intentar_envio_multipart(url, body, content_type)
        if ok:
            return True, detalle
        ultimo_error = detalle
        if intento < len(pausas) and pausas[intento] > 0:
            time.sleep(pausas[intento])

    return False, f"Guardado local OK (pendiente tras {total_intentos} intentos: {ultimo_error})."
