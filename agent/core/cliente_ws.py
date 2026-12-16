"""Cliente WebSocket en hilo demonio con heartbeat cada 10 s y soporte ws:// / wss://."""

import json
import logging
import threading
import time
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

from core.configuracion import obtener_url_servidor

_LOGGER = logging.getLogger("evidens.ws")
HEARTBEAT_INTERVAL_SEC: float = 10.0
RECONNECT_DELAY_SEC: float = 4.0


def construir_url_ws_estacion(station_token: str) -> str:
    """Deriva automáticamente el esquema WebSocket seguro (wss) o LAN (ws) desde la URL configurada."""
    base = obtener_url_servidor().rstrip("/")
    partes = urlsplit(base if "://" in base else f"//{base}", scheme="https")
    esquema = "wss" if partes.scheme.lower() == "https" else "ws"
    ruta_base = partes.path.rstrip("/")
    return urlunsplit((esquema, partes.netloc, f"{ruta_base}/ws/monitor/station/{station_token}", "", ""))


def _construir_payload_alerta(alerta: dict[str, Any]) -> str:
    return json.dumps({
        "type": "alert",
        "hora": str(alerta.get("hora", "")),
        "motivo": str(alerta.get("termino_detectado", "ALERTA")),
        "ventana": str(alerta.get("ventana", ""))[:200],
        "proceso": str(alerta.get("proceso", ""))[:80],
        "clip": str(alerta.get("clip_evidencia", "")),
        "detalle": str(alerta.get("detalle", ""))[:300],
    })


class ClienteWebSocketEstacion:
    """Mantiene conexión WebSocket con el backend para heartbeats y órdenes instantáneas."""

    def __init__(
        self, station_token: str, on_orden: Callable[[dict[str, Any]], None]
    ) -> None:
        self._token = station_token.strip()
        self._on_orden = on_orden
        self._activo = False
        self._conectado = False
        self._lock = threading.Lock()
        self._ws: Any = None
        self._hilo: threading.Thread | None = None

    @property
    def esta_conectado(self) -> bool:
        return self._conectado

    def iniciar(self) -> None:
        if not self._token or self._activo:
            return
        self._activo = True
        self._hilo = threading.Thread(target=self._bucle_reconexion, daemon=True)
        self._hilo.start()

    def detener(self) -> None:
        self._activo = False
        self._conectado = False
        with self._lock:
            ws = self._ws
            self._ws = None
        if ws is not None:
            try:
                ws.close()
            except Exception:
                pass

    def enviar_alerta(self, alerta: dict[str, Any]) -> bool:
        """Envía una alerta al instante por WebSocket; devuelve False si debe usar HTTP."""
        with self._lock:
            ws = self._ws if self._conectado else None
        if ws is None:
            return False
        try:
            ws.send(_construir_payload_alerta(alerta))
            return True
        except Exception:
            return False

    def _bucle_reconexion(self) -> None:
        try:
            from websockets.sync.client import connect as ws_connect
        except ImportError:
            return
        while self._activo:
            self._ejecutar_sesion_ws(ws_connect)
            if self._activo:
                time.sleep(RECONNECT_DELAY_SEC)

    def _ejecutar_sesion_ws(self, ws_connect: Any) -> None:
        url = construir_url_ws_estacion(self._token)
        try:
            with ws_connect(url, open_timeout=10.0, close_timeout=2.0) as ws:
                self._registrar_socket(ws)
                self._atender_socket(ws)
        except Exception as exc:
            _LOGGER.warning("WebSocket estación (%s) desconectado/rechazado: %s", url, exc)
        finally:
            self._limpiar_socket()

    def _registrar_socket(self, ws: Any) -> None:
        with self._lock:
            self._ws = ws
            self._conectado = True

    def _limpiar_socket(self) -> None:
        with self._lock:
            self._conectado = False
            self._ws = None

    def _atender_socket(self, ws: Any) -> None:
        ultimo_latido = 0.0
        while self._activo:
            ahora = time.time()
            if (ahora - ultimo_latido) >= HEARTBEAT_INTERVAL_SEC:
                ws.send(json.dumps({"type": "heartbeat"}))
                ultimo_latido = ahora
            self._leer_mensaje_no_bloqueante(ws)

    def _leer_mensaje_no_bloqueante(self, ws: Any) -> None:
        try:
            crudo = ws.recv(timeout=1.0)
        except TimeoutError:
            return
        datos = json.loads(str(crudo))
        if isinstance(datos, dict) and datos.get("type") == "control":
            self._on_orden(datos)
