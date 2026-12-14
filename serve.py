"""Lanzador unificado de desarrollo para EVIDENS (Backend FastAPI + Frontend Angular)."""

import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"


def _detener_arbol(proceso: subprocess.Popen[bytes] | None) -> None:
    if proceso is None or proceso.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proceso.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    proceso.terminate()


def _resolver_npm() -> str:
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_cmd:
        raise FileNotFoundError("No se encontró 'npm' en el PATH del sistema.")
    return npm_cmd


def _obtener_ip_lan() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return str(s.getsockname()[0])
    except OSError:
        return "127.0.0.1"


def _imprimir_cabecera() -> None:
    ip_lan = _obtener_ip_lan()
    print("=" * 64)
    print("  EVIDENS - Entorno Local Unificado (Backend + Panel Docente)")
    print("  Panel Docente : http://localhost:4200")
    print(f"  IP LAN Agente : http://{ip_lan}:8000  (usar en evidens_config.json)")
    print("  Backend API   : http://localhost:8000/docs")
    print("  Salud API     : http://localhost:8000/health")
    print("  Presione Ctrl+C para detener ambos servicios limpiamente.")
    print("=" * 64)


def main() -> int:
    npm_exe = _resolver_npm()
    _imprimir_cabecera()

    backend_cmd = [
        sys.executable, "-m", "uvicorn", "app.main:app",
        "--reload", "--host", "0.0.0.0", "--port", "8000",
    ]
    frontend_cmd = [npm_exe, "start"]

    proc_back: subprocess.Popen[bytes] | None = None
    proc_front: subprocess.Popen[bytes] | None = None
    try:
        proc_back = subprocess.Popen(backend_cmd, cwd=BACKEND_DIR)
        proc_front = subprocess.Popen(frontend_cmd, cwd=FRONTEND_DIR)
        while proc_back.poll() is None and proc_front.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nDeteniendo Backend y Frontend de EVIDENS...")
    finally:
        _detener_arbol(proc_front)
        _detener_arbol(proc_back)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
