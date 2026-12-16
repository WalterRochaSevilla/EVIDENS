"""Estado en memoria para heartbeats, alertas en vivo, órdenes remotas y estado Offline."""

import time
from dataclasses import dataclass, field
from typing import Any

HEARTBEAT_TIMEOUT_SECONDS = 25.0


@dataclass
class _StationLiveState:
    alerts: list[dict[str, Any]] = field(default_factory=list)
    pending_delta_sec: int = 0
    pending_action: str = ""
    annulment_reason: str = ""
    closed_status: str = ""  # "finished" | "annulled"
    last_heartbeat_at: float = 0.0


_LIVE_STATES: dict[str, _StationLiveState] = {}


def _get_or_create(station_token: str) -> _StationLiveState:
    key = station_token.strip().upper()
    if key not in _LIVE_STATES:
        _LIVE_STATES[key] = _StationLiveState()
    return _LIVE_STATES[key]


def record_heartbeat(station_token: str, now: float | None = None) -> bool:
    """Registra latido reciente y devuelve True si la estación acababa de estar Offline."""
    state = _get_or_create(station_token)
    ts = time.time() if now is None else now
    was_offline = state.last_heartbeat_at <= 0 or (ts - state.last_heartbeat_at) > HEARTBEAT_TIMEOUT_SECONDS
    state.last_heartbeat_at = ts
    return was_offline


def mark_disconnected(station_token: str) -> None:
    state = _LIVE_STATES.get(station_token.strip().upper())
    if state is not None:
        state.last_heartbeat_at = 0.0


def is_station_online(
    station_token: str, status: str, now: float | None = None
) -> bool:
    """Retorna False si pasan > 25 s sin señal en estaciones activas o esperando VLSM."""
    if status in ("finished", "annulled"):
        return False
    state = _LIVE_STATES.get(station_token.strip().upper())
    if state is None or state.last_heartbeat_at <= 0:
        return False
    ts = time.time() if now is None else now
    return (ts - state.last_heartbeat_at) <= HEARTBEAT_TIMEOUT_SECONDS


def record_alert(station_token: str, alert: dict[str, Any]) -> None:
    state = _get_or_create(station_token)
    state.last_heartbeat_at = time.time()
    state.alerts.append(alert)
    if len(state.alerts) > 200:
        state.alerts = state.alerts[-200:]


def get_alerts(station_token: str) -> list[dict[str, Any]]:
    state = _LIVE_STATES.get(station_token.strip().upper())
    return list(state.alerts) if state else []


def queue_time_delta(station_tokens: list[str], delta_seconds: int) -> None:
    for token in station_tokens:
        state = _get_or_create(token)
        if not state.closed_status:
            state.pending_delta_sec += delta_seconds


def queue_station_action(station_token: str, action: str, motivo: str = "") -> None:
    state = _get_or_create(station_token)
    state.pending_action = action
    if action == "ANULADO_POR_DOCENTE":
        state.closed_status = "annulled"
        if motivo.strip():
            state.annulment_reason = motivo.strip()
    elif action == "FINALIZADO_POR_DOCENTE":
        state.closed_status = "finished"


def get_annulment_reason(station_token: str) -> str:
    state = _LIVE_STATES.get(station_token.strip().upper())
    return state.annulment_reason if state else ""


def mark_station_closed(station_token: str, motivo_cierre: str) -> None:
    state = _get_or_create(station_token)
    state.closed_status = "annulled" if "ANULAD" in motivo_cierre.upper() else "finished"


def consume_control_for_station(station_token: str) -> tuple[str, int]:
    """Devuelve (accion, delta_segundos) consumiendo el delta pendiente una sola vez."""
    state = _LIVE_STATES.get(station_token.strip().upper())
    if state is None:
        return "", 0
    delta = state.pending_delta_sec
    state.pending_delta_sec = 0
    return state.pending_action, delta


def resolve_station_status(
    station_token: str, enabled: bool, has_evidence: bool
) -> str:
    state = _LIVE_STATES.get(station_token.strip().upper())
    if state and state.closed_status:
        return state.closed_status
    if has_evidence:
        return "finished"
    return "active" if enabled else "waiting_vlsm"
