"""Pruebas unitarias para heartbeat (25 s), is_online y MonitorWebSocketManager."""

import asyncio
from typing import Any

from app.schemas.evidence import StationAlertItem
from app.services import monitor_state
from app.services.ws_manager import MonitorWebSocketManager


class _FakeWebSocket:
    def __init__(self) -> None:
        self.accepted = False
        self.sent: list[dict[str, Any]] = []

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, data: dict[str, Any]) -> None:
        self.sent.append(data)


def test_heartbeat_y_is_online_timeout_25_segundos() -> None:
    token = "WS_TEST_TOK_01"
    t0 = 1000.0
    monitor_state.record_heartbeat(token, now=t0)

    assert monitor_state.is_station_online(token, "active", now=t0 + 10.0) is True
    assert monitor_state.is_station_online(token, "waiting_vlsm", now=t0 + 25.0) is True
    assert monitor_state.is_station_online(token, "active", now=t0 + 26.0) is False
    assert monitor_state.is_station_online(token, "finished", now=t0 + 5.0) is False

    monitor_state.record_heartbeat(token, now=t0 + 30.0)
    assert monitor_state.is_station_online(token, "active", now=t0 + 35.0) is True
    monitor_state.mark_disconnected(token)
    assert monitor_state.is_station_online(token, "active", now=t0 + 36.0) is False


def test_ws_manager_empuja_ordenes_y_notifica_docentes() -> None:
    mgr = MonitorWebSocketManager()
    ws_docente = _FakeWebSocket()
    ws_estacion = _FakeWebSocket()

    async def _run() -> None:
        await mgr.connect_teacher(12, ws_docente)  # type: ignore[arg-type]
        await mgr.connect_station("EST123", ws_estacion)  # type: ignore[arg-type]
        assert ws_docente.accepted and ws_estacion.accepted

        enviado = await mgr.push_to_station("est123", {"type": "control", "habilitado": True})
        assert enviado is True
        assert ws_estacion.sent == [{"type": "control", "habilitado": True}]

        await mgr.broadcast_to_teachers(12, {"type": "alert", "motivo": "USB_CONECTADO"})
        assert ws_docente.sent == [{"type": "alert", "motivo": "USB_CONECTADO"}]

        mgr.disconnect_station("EST123", ws_estacion)  # type: ignore[arg-type]
        mgr.disconnect_teacher(12, ws_docente)  # type: ignore[arg-type]
        assert await mgr.push_to_station("EST123", {"type": "control"}) is False

    asyncio.run(_run())


def test_alerta_con_detalle_opcional_retrocompatible() -> None:
    sin_detalle = StationAlertItem(motivo="USB_CONECTADO")
    assert sin_detalle.detalle == ""
    con_detalle = StationAlertItem(
        hora="10:15:00",
        motivo="PROMPT_VLSM_SUBNETEO",
        ventana="Brave",
        proceso="brave.exe",
        detalle="Regla PROMPT_VLSM: «haz un vlsm»",
    )
    assert "vlsm" in con_detalle.detalle.lower()
