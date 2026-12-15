"""Gestor de conexiones WebSocket por session_id (docentes) y station_token (estaciones)."""

from typing import Any

from fastapi import WebSocket


class MonitorWebSocketManager:
    """Administra sockets activos para empujar eventos y órdenes en tiempo real."""

    def __init__(self) -> None:
        self._teachers: dict[int, set[WebSocket]] = {}
        self._stations: dict[str, WebSocket] = {}

    async def connect_teacher(self, session_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._teachers.setdefault(session_id, set()).add(ws)

    def disconnect_teacher(self, session_id: int, ws: WebSocket) -> None:
        grupo = self._teachers.get(session_id)
        if grupo is not None:
            grupo.discard(ws)
            if not grupo:
                self._teachers.pop(session_id, None)

    async def connect_station(self, station_token: str, ws: WebSocket) -> None:
        await ws.accept()
        self._stations[station_token.strip().upper()] = ws

    def disconnect_station(self, station_token: str, ws: WebSocket) -> None:
        clave = station_token.strip().upper()
        if self._stations.get(clave) is ws:
            self._stations.pop(clave, None)

    async def broadcast_to_teachers(self, session_id: int, payload: dict[str, Any]) -> None:
        sockets = list(self._teachers.get(session_id, set()))
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect_teacher(session_id, ws)

    async def push_to_station(self, station_token: str, payload: dict[str, Any]) -> bool:
        clave = station_token.strip().upper()
        ws = self._stations.get(clave)
        if ws is None:
            return False
        try:
            await ws.send_json(payload)
            return True
        except Exception:
            self.disconnect_station(clave, ws)
            return False


ws_manager = MonitorWebSocketManager()
