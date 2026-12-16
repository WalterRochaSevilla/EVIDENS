"""Router WebSocket para monitoreo en tiempo real (estaciones con heartbeat 10 s y panel docente)."""

from typing import Any

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from app.core.database import SessionFactory
from app.repositories import session_repository, token_repository
from app.services import auth_service, monitor_state, session_service
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["Monitor WebSocket"])


async def _cargar_token_estacion(station_token: str) -> tuple[int, str, bool, int] | None:
    async with SessionFactory() as db:
        tok = await token_repository.get_token_by_code(db, station_token)
        if tok is None:
            return None
        restantes = session_service.calcular_segundos_restantes(tok.session) if tok.session else 5400
        return tok.session_id, tok.token, tok.enabled_at is not None, restantes


async def _procesar_mensaje_estacion(
    session_id: int,
    station_token: str,
    data: dict[str, Any],
    ws: WebSocket,
    primer_heartbeat: bool = False,
) -> bool:
    msg_type = str(data.get("type", "")).lower()
    if msg_type == "heartbeat":
        volvio = monitor_state.record_heartbeat(station_token)
        await ws.send_json({"type": "ack"})
        if volvio or primer_heartbeat:
            await ws_manager.broadcast_to_teachers(
                session_id, {"type": "station_online", "station_token": station_token}
            )
        return True
    if msg_type == "alert":
        alerta = {
            "hora": str(data.get("hora", "")),
            "motivo": str(data.get("motivo", "ALERTA")),
            "ventana": str(data.get("ventana", ""))[:200],
            "proceso": str(data.get("proceso", ""))[:80],
            "clip": str(data.get("clip", "")),
            "detalle": str(data.get("detalle", ""))[:300],
        }
        monitor_state.record_alert(station_token, alerta)
        await ws_manager.broadcast_to_teachers(
            session_id, {"type": "alert", "station_token": station_token, "alert": alerta}
        )
    return False


@router.websocket("/ws/monitor/station/{station_token}")
async def ws_monitor_station(websocket: WebSocket, station_token: str) -> None:
    info = await _cargar_token_estacion(station_token)
    if info is None:
        await websocket.close(code=1008)
        return
    session_id, token_norm, habilitado, restantes = info
    await ws_manager.connect_station(token_norm, websocket)
    monitor_state.record_heartbeat(token_norm)
    await ws_manager.broadcast_to_teachers(
        session_id, {"type": "station_connected", "station_token": token_norm}
    )
    if habilitado:
        await ws_manager.push_to_station(
            token_norm, {"type": "control", "habilitado": True, "remaining_seconds": restantes}
        )
    try:
        primer_hb = True
        while True:
            data = await websocket.receive_json()
            if isinstance(data, dict):
                fue_hb = await _procesar_mensaje_estacion(
                    session_id, token_norm, data, websocket, primer_heartbeat=primer_hb
                )
                if fue_hb:
                    primer_hb = False
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        ws_manager.disconnect_station(token_norm, websocket)
        monitor_state.mark_disconnected(token_norm)
        await ws_manager.broadcast_to_teachers(
            session_id, {"type": "station_disconnected", "station_token": token_norm}
        )


@router.websocket("/ws/monitor/teacher/{session_id}")
async def ws_monitor_teacher(
    websocket: WebSocket, session_id: int, token: str = Query(default="")
) -> None:
    try:
        async with SessionFactory() as db:
            teacher = await auth_service.resolve_teacher_from_token(db, token)
            session = await session_repository.get_session_by_id(db, session_id)
            session_service.require_session_owner(session, teacher.id)
    except HTTPException:
        await websocket.close(code=1008)
        return

    await ws_manager.connect_teacher(session_id, websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        ws_manager.disconnect_teacher(session_id, websocket)
