"""Pruebas unitarias para bcrypt directo, JWT HS256, auth_service y GET /ping."""

import asyncio
import types

import pytest
from fastapi import HTTPException

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.main import ping
from app.schemas.auth import LoginRequest
from app.services import auth_service


def test_bcrypt_directo_y_jwt_hs256() -> None:
    hashed = hash_password("ClaveSegura2026!")
    assert hashed.startswith("$2")
    assert verify_password("ClaveSegura2026!", hashed) is True
    assert verify_password("Incorrecta", hashed) is False

    token = create_access_token(subject="7", extra_claims={"role": "teacher"})
    claims = decode_access_token(token)
    assert claims["sub"] == "7"
    assert claims["role"] == "teacher"

    with pytest.raises(HTTPException) as exc:
        decode_access_token("token.invalido.firma")
    assert exc.value.status_code == 401


def test_authenticate_teacher_exige_rol_teacher_y_password(monkeypatch) -> None:
    docente = types.SimpleNamespace(
        id=1, name="Ing. Docente", email="docente@ucb.edu.bo", role="teacher",
        hashed_password=hash_password("Secreta123"),
    )
    estudiante = types.SimpleNamespace(
        id=2, name="Alumno", email="alumno@ucb.edu.bo", role="student",
        hashed_password=hash_password("Secreta123"),
    )

    async def _fake_get_by_email(_db, email: str):
        return docente if email == "docente@ucb.edu.bo" else estudiante if email == "alumno@ucb.edu.bo" else None

    monkeypatch.setattr(auth_service.user_repository, "get_by_email", _fake_get_by_email)

    resp = asyncio.run(
        auth_service.authenticate_teacher(None, LoginRequest(email="docente@ucb.edu.bo", password="Secreta123"))  # type: ignore[arg-type]
    )
    assert resp.token_type == "bearer"
    assert resp.user.email == "docente@ucb.edu.bo"

    with pytest.raises(HTTPException) as err_role:
        asyncio.run(auth_service.authenticate_teacher(None, LoginRequest(email="alumno@ucb.edu.bo", password="Secreta123")))  # type: ignore[arg-type]
    assert err_role.value.status_code == 401

    with pytest.raises(HTTPException) as err_pass:
        asyncio.run(auth_service.authenticate_teacher(None, LoginRequest(email="docente@ucb.edu.bo", password="Mala")))  # type: ignore[arg-type]
    assert err_pass.value.status_code == 401


def test_flexible_jwt_query_y_ping_sin_db(monkeypatch) -> None:
    docente = types.SimpleNamespace(id=5, name="Doc", email="doc@ucb.edu.bo", role="teacher")

    async def _fake_get_by_id(_db, uid: int):
        return docente if uid == 5 else None

    monkeypatch.setattr(auth_service.user_repository, "get_by_id", _fake_get_by_id)
    jwt_tok = create_access_token(subject="5", extra_claims={"role": "teacher"})

    u_query = asyncio.run(auth_service.get_current_teacher_flexible(authorization=None, token=jwt_tok, db=None))  # type: ignore[arg-type]
    assert u_query.id == 5

    u_header = asyncio.run(auth_service.get_current_teacher_flexible(authorization=f"Bearer {jwt_tok}", token=None, db=None))  # type: ignore[arg-type]
    assert u_header.id == 5

    assert asyncio.run(ping()) == {"status": "alive"}
