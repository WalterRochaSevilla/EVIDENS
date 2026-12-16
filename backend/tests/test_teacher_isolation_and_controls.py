"""Pruebas unitarias para aislamiento por docente, observaciones persistentes y anulación con motivo."""

import asyncio
import types
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.schemas.session import ExamSessionCreate, TokenValidateRequest, VlsmGroupSchema
from app.services import session_service, token_service
from app.services.ws_manager import MonitorWebSocketManager


def test_aislamiento_por_docente_y_sesiones_legacy() -> None:
    sesion_doc1 = types.SimpleNamespace(id=1, config={"teacher_id": 1, "name": "Parcial 1"})
    sesion_legacy = types.SimpleNamespace(id=2, config={"name": "Parcial Antiguo sin dueño"})

    assert session_service.session_belongs_to_teacher(sesion_doc1, 1) is True  # type: ignore[arg-type]
    assert session_service.session_belongs_to_teacher(sesion_doc1, 2) is False  # type: ignore[arg-type]
    assert session_service.session_belongs_to_teacher(sesion_legacy, 1) is False  # type: ignore[arg-type]
    assert session_service.session_belongs_to_teacher(sesion_legacy, 2) is False  # type: ignore[arg-type]


def test_conflicto_409_aplica_por_docente_y_token_identifica_sesion(monkeypatch) -> None:
    sesiones_activas = [
        types.SimpleNamespace(
            id=10,
            type="parcial",
            started_at=datetime.now(timezone.utc),
            ended_at=None,
            config={
                "teacher_id": 1,
                "name": "Parcial Docente 1",
                "general_token": "R1-AAAA11",
                "duration_minutes": 90,
                "vlsm_groups": [{"name": "GRUPO 1", "content": "10.0.0.0/24", "students": []}],
            },
        )
    ]

    async def _fake_list_active(_db):
        return sesiones_activas

    async def _fake_create(_db, nueva):
        nueva.id = 11
        sesiones_activas.append(nueva)
        return nueva

    monkeypatch.setattr(session_service.session_repository, "list_active_sessions", _fake_list_active)
    monkeypatch.setattr(session_service.session_repository, "create_session", _fake_create)

    payload = ExamSessionCreate(
        name="Parcial Docente 2",
        type="parcial",
        general_token="R1-BBBB22",
        duration_minutes=90,
        vlsm_groups=[VlsmGroupSchema(name="GRUPO 1", content="192.168.0.0/24", students=[])],
    )
    docente_1 = types.SimpleNamespace(id=1, name="Docente 1", email="d1@ucb.edu.bo")
    docente_2 = types.SimpleNamespace(id=2, name="Docente 2", email="d2@ucb.edu.bo")

    # Docente 1 ya tiene sesión activa -> 409 Conflict
    with pytest.raises(HTTPException) as exc_409:
        asyncio.run(session_service.create_session(None, payload, docente_1))  # type: ignore[arg-type]
    assert exc_409.value.status_code == 409

    # Docente 2 puede crear su propia sesión activa sin interferir con Docente 1
    creada = asyncio.run(session_service.create_session(None, payload, docente_2))  # type: ignore[arg-type]
    assert creada.id == 11
    assert sesiones_activas[-1].config["teacher_id"] == 2
    assert sesiones_activas[-1].config["teacher_email"] == "d2@ucb.edu.bo"

    # El código general identifica inequívocamente la sesión de cada docente
    s1, _ = token_service._resolver_sesion_por_token(sesiones_activas, "R1-AAAA11")  # type: ignore[arg-type]
    s2, _ = token_service._resolver_sesion_por_token(sesiones_activas, "R1-BBBB22")  # type: ignore[arg-type]
    assert s1.id == 10
    assert s2.id == 11


def test_observaciones_y_anulacion_con_motivo_persisten_en_config(monkeypatch) -> None:
    session_obj = types.SimpleNamespace(
        id=20,
        type="parcial",
        started_at=datetime.now(timezone.utc),
        ended_at=None,
        config={"teacher_id": 5, "name": "Parcial 2", "duration_minutes": 90},
    )
    token_obj = types.SimpleNamespace(
        id=77,
        session_id=20,
        student_id=3,
        token="TOK_EST_77",
        station_mac="AA:BB:CC:DD:EE:FF",
        vlsm_group="GRUPO 1",
        validated_at=datetime.now(timezone.utc),
        enabled_at=datetime.now(timezone.utc),
        student=types.SimpleNamespace(name="Carlos Ruiz"),
        session=session_obj,
        evidence=None,
    )

    async def _fake_get_token(_db, _tid):
        return token_obj

    async def _fake_save_session(_db, s):
        return s

    async def _fake_noop(*_args, **_kwargs):
        return True

    monkeypatch.setattr(token_service.token_repository, "get_token_by_id", _fake_get_token)
    monkeypatch.setattr(token_service.session_repository, "save_session", _fake_save_session)
    monkeypatch.setattr(token_service.ws_manager, "broadcast_to_teachers", _fake_noop)
    monkeypatch.setattr(token_service.ws_manager, "push_to_station", _fake_noop)

    docente = types.SimpleNamespace(id=5, name="Ing. Docente", email="doc@ucb.edu.bo")
    res_obs = asyncio.run(
        token_service.add_station_observation(None, 77, "5 ptos menos por conversar", docente)  # type: ignore[arg-type]
    )
    assert len(res_obs.observations) == 1
    assert res_obs.observations[0].texto == "5 ptos menos por conversar"
    assert session_obj.config["station_observations"]["77"][0]["texto"] == "5 ptos menos por conversar"

    # Anulación incondicional con 0 alertas y motivo libre
    res_anul = asyncio.run(
        token_service.send_station_action(None, 77, "ANULADO_POR_DOCENTE", 5, motivo="Habló con compañero")  # type: ignore[arg-type]
    )
    assert res_anul.status == "annulled"
    assert res_anul.annulment_reason == "Habló con compañero"
    assert session_obj.config["station_annulments"]["77"] == "Habló con compañero"


def test_flujo_completo_crear_sesion_validar_token_listar_estaciones_y_ws(monkeypatch) -> None:
    """Reproduce: docente crea sesión -> estudiante valida R1-XXXXXX -> aparece en monitor y dispara WS."""
    sesiones_bd: list[types.SimpleNamespace] = []
    tokens_bd: list[object] = []

    class _FakeTeacherWs:
        def __init__(self) -> None:
            self.sent: list[dict[str, object]] = []

        async def accept(self) -> None:
            return None

        async def send_json(self, data: dict[str, object]) -> None:
            self.sent.append(data)

    class _TokenSinSessionLazy:
        """Simula un ExamToken sin relación .session cargada (dispararía MissingGreenlet si se accede)."""

        def __init__(self, tok: object, student: object) -> None:
            self.id = getattr(tok, "id")
            self.session_id = getattr(tok, "session_id")
            self.student_id = getattr(tok, "student_id")
            self.token = getattr(tok, "token")
            self.station_mac = getattr(tok, "station_mac")
            self.vlsm_group = getattr(tok, "vlsm_group")
            self.validated_at = getattr(tok, "validated_at")
            self.enabled_at = getattr(tok, "enabled_at")
            self.student = student
            self.evidence = None

        @property
        def session(self) -> object:
            raise RuntimeError("MissingGreenlet: relación session no cargada")

    mgr = MonitorWebSocketManager()
    ws_docente = _FakeTeacherWs()
    monkeypatch.setattr(token_service, "ws_manager", mgr)

    async def _fake_list_active(_db):
        return sesiones_bd

    async def _fake_get_session(_db, sid):
        return next((s for s in sesiones_bd if s.id == sid), None)

    async def _fake_create_session(_db, nueva):
        nueva.id = 42
        # Simula teacher_id deserializado como str desde JSONB para probar normalización int/str
        nueva.config["teacher_id"] = str(nueva.config["teacher_id"])
        sesiones_bd.append(nueva)
        return nueva

    estudiante_obj = types.SimpleNamespace(id=9, name="Rocha Sevilla Walter Marcelo")

    async def _fake_get_or_create_student(_db, _name):
        return estudiante_obj

    async def _fake_get_tok_by_pair(_db, _sid, _stid):
        return None

    async def _fake_list_tokens(_db, sid):
        return [t for t in tokens_bd if getattr(t, "session_id") == sid]

    async def _fake_create_token(_db, tok_obj):
        tok_obj.id = 101
        tokens_bd.append(_TokenSinSessionLazy(tok_obj, estudiante_obj))
        return tok_obj

    monkeypatch.setattr(session_service.session_repository, "list_active_sessions", _fake_list_active)
    monkeypatch.setattr(session_service.session_repository, "get_session_by_id", _fake_get_session)
    monkeypatch.setattr(session_service.session_repository, "create_session", _fake_create_session)
    monkeypatch.setattr(token_service.token_repository, "get_or_create_student", _fake_get_or_create_student)
    monkeypatch.setattr(token_service.token_repository, "get_token_by_session_and_student", _fake_get_tok_by_pair)
    monkeypatch.setattr(token_service.token_repository, "list_tokens_by_session", _fake_list_tokens)
    monkeypatch.setattr(token_service.token_repository, "create_token", _fake_create_token)

    async def _run() -> None:
        docente = types.SimpleNamespace(id=7, name="Mgr. Redes", email="doc@ucb.edu.bo")
        payload_sesion = ExamSessionCreate(
            name="1er Parcial - Semestre II-2026",
            type="parcial",
            general_token="R1-TEST99",
            duration_minutes=90,
            vlsm_groups=[VlsmGroupSchema(name="GRUPO 5", content="10.0.0.0/24", students=[])],
        )
        creada = await session_service.create_session(None, payload_sesion, docente)  # type: ignore[arg-type]
        await mgr.connect_teacher(creada.id, ws_docente)  # type: ignore[arg-type]

        # Estudiante valida código general
        val = await token_service.validate_student_token(
            None,  # type: ignore[arg-type]
            TokenValidateRequest(
                token="R1-TEST99",
                student_name="Rocha Sevilla Walter Marcelo",
                station_mac="F8:5E:A0:64:0F:46",
            ),
        )
        assert val.valid is True
        assert val.session_id == 42
        assert val.vlsm_group == "GRUPO 5"

        # 1) Se disparó broadcast inmediato al WS del docente
        assert any(m.get("type") == "station_joined" and m.get("station_token") == val.station_token for m in ws_docente.sent)

        # 2) El listado de estaciones devuelve al estudiante sin disparar MissingGreenlet
        estaciones = await token_service.list_session_stations(None, creada.id, 7)  # type: ignore[arg-type]
        assert len(estaciones) == 1
        assert estaciones[0].student_name == "Rocha Sevilla Walter Marcelo"
        assert estaciones[0].vlsm_group == "GRUPO 5"
        assert estaciones[0].status == "waiting_vlsm"
        assert estaciones[0].is_online is True

    asyncio.run(_run())

