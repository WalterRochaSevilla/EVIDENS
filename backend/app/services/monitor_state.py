"""Estado en memoria para alertas en vivo, órdenes remotas y ajustes de tiempo por estación."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class _StationLiveState:
    alerts: list[dict[str, Any]] = field(default_factory=list)
    pending_delta_sec: int = 0
    pending_action: str = ""
    closed_status: str = ""  # "finished" | "annulled"


_LIVE_STATES: dict[str, _StationLiveState] = {}


def _get_or_create(station_token: str) -> _StationLiveState:
    key = station_token.strip().upper()
    if key not in _LIVE_STATES:
        _LIVE_STATES[key] = _StationLiveState()
    return _LIVE_STATES[key]


def record_alert(station_token: str, alert: dict[str, Any]) -> None:
    state = _get_or_create(station_token)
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


def queue_station_action(station_token: str, action: str) -> None:
    state = _get_or_create(station_token)
    state.pending_action = action
    if action == "ANULADO_POR_DOCENTE":
        state.closed_status = "annulled"
    elif action == "FINALIZADO_POR_DOCENTE":
        state.closed_status = "finished"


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
