"""Configuración de entorno y sys.path para pruebas unitarias del backend."""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret-key-evidens")
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost/evidens_test")
