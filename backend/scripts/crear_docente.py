"""Script interactivo para crear o actualizar una cuenta docente (role='teacher') en Neon."""

import asyncio
import getpass
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionFactory
from app.core.security import hash_password
from app.models.user import User
from app.repositories import user_repository


async def upsert_teacher(name: str, email: str, password: str) -> str:
    clean_email = email.strip().lower()
    clean_name = name.strip()
    hashed = hash_password(password)
    async with SessionFactory() as db:
        existing = await user_repository.get_by_email(db, clean_email)
        if existing is not None:
            existing.name = clean_name
            existing.role = "teacher"
            existing.hashed_password = hashed
            await db.commit()
            return f"Docente actualizado correctamente: {clean_name} <{clean_email}>"

        nuevo = User(name=clean_name, email=clean_email, hashed_password=hashed, role="teacher")
        db.add(nuevo)
        await db.commit()
        return f"Docente creado correctamente: {clean_name} <{clean_email}>"


def main() -> int:
    print("=== EVIDENS — Registro / Actualización de Cuenta Docente ===")
    name = input("Nombre completo del docente: ").strip()
    email = input("Correo institucional: ").strip().lower()
    password = getpass.getpass("Contraseña: ")
    confirm = getpass.getpass("Confirmar contraseña: ")

    if not name or not email or not password:
        print("Error: nombre, correo y contraseña son obligatorio(s).")
        return 1
    if len(password) < 6:
        print("Error: la contraseña debe tener al menos 6 caracteres.")
        return 1
    if password != confirm:
        print("Error: las contraseñas no coinciden.")
        return 1

    mensaje = asyncio.run(upsert_teacher(name, email, password))
    print(f"\n✔ {mensaje}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
