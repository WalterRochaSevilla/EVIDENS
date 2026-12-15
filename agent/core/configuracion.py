"""Configuración, selección segura de disco fijo y constantes del cliente portable EVIDENS."""

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import psutil

APP_NAME: str = "EVIDENS - Cliente de Examen"
APP_VERSION: str = "0.6.0"
APP_USER_MODEL_ID: str = "UCB.EVIDENS.ClienteExamen.1.0"

_PIN_DOCENTE_SHA256: str = "158a323a7ba44870f23d96f1516dd70aa48e9a72db4ebb026b0a89e212a208ab"

DEFAULT_SERVER_URL: str = os.getenv("EVIDENS_SERVER_URL", "https://evidens-api.onrender.com")
DEFAULT_WS_URL: str = os.getenv("EVIDENS_WS_URL", "wss://evidens-api.onrender.com")
_url_servidor_activa: str | None = None

CHECKPOINT_INTERVAL_SEC: int = 3
SERVER_POLL_INTERVAL_SEC: int = 5
BUFFER_VIDEO_SECONDS: int = 20
INACTIVITY_ALERT_SECONDS: int = 600

SYSTEM_ROOT: Path = Path(os.getenv("SystemRoot", "C:\\Windows"))
HOSTS_FILE_PATH: Path = SYSTEM_ROOT / "System32" / "drivers" / "etc" / "hosts"

HOSTS_TAG_START: str = "# === INICIO BLOQUEO EVIDENS ==="
HOSTS_TAG_END: str = "# === FIN BLOQUEO EVIDENS ==="

PACKET_TRACER_PROCESS_KEYWORDS: tuple[str, ...] = ("packettracer", "ciscopt")

# Solo se permite copiar/pegar entre ventanas del propio Packet Tracer (Bloc de notas genera alerta)
PROCESOS_ORIGEN_COPIA_PERMITIDOS: tuple[str, ...] = ("packettracer", "ciscopt")

PROCESOS_PROHIBIDOS: tuple[str, ...] = (
    "taskmgr.exe",
    "processhacker.exe",
    "procexp.exe",
    "antigravity.exe",
    "cursor.exe",
    "windsurf.exe",
    "code.exe",
    "notepad.exe",
    "notepad++.exe",
    "wordpad.exe",
    "winword.exe",
)

PALABRAS_ALERTA_VENTANA: tuple[str, ...] = (
    "antigravity", "cursor", "windsurf", "visual studio code", "bloc de notas", "notepad",
    "deepseek", "chatgpt", "claude", "gemini", "perplexity", "copilot", "openai", "grok",
    "poe", "mistral", "blackbox", "phind", "notebooklm", "stackoverflow",
    "google drive", "drive.google", "mega.nz", "mediafire", "onedrive", "dropbox", "wetransfer",
    "whatsapp", "telegram", "discord", "facebook", "messenger", "instagram",
    "administrador de tareas", "task manager",
)

DOMINIOS_BLOQUEO_DEFECTO: list[str] = [
    "deepseek.com", "chat.deepseek.com", "chatgpt.com", "chat.openai.com", "openai.com",
    "claude.ai", "gemini.google.com", "perplexity.ai", "copilot.microsoft.com",
    "blackbox.ai", "grok.com", "poe.com", "github.com", "stackoverflow.com",
    "drive.google.com", "docs.google.com", "mega.nz", "mega.io", "mediafire.com",
    "onedrive.live.com", "dropbox.com", "wetransfer.com",
    "discord.com", "web.whatsapp.com", "whatsapp.com", "web.telegram.org", "t.me",
    "facebook.com", "messenger.com", "instagram.com",
]


def obtener_directorio_ejecutable() -> Path:
    """Retorna la carpeta donde reside el ejecutable (.exe) o la raíz de agent/ en desarrollo."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _normalizar_url_servidor(url: str) -> str:
    limpia = url.strip().rstrip("/")
    if limpia and not limpia.startswith(("http://", "https://")):
        return f"http://{limpia}"
    return limpia


def obtener_url_guardada() -> str | None:
    """Lee server_url desde evidens_config.json junto al ejecutable si existe."""
    ruta_cfg = obtener_directorio_ejecutable() / "evidens_config.json"
    if not ruta_cfg.exists():
        return None
    try:
        datos = json.loads(ruta_cfg.read_text(encoding="utf-8"))
        url = _normalizar_url_servidor(str(datos.get("server_url", "")))
        return url or None
    except Exception:
        return None


def establecer_url_servidor_activa(nueva_url: str | None) -> str:
    """Fija en memoria la URL activa resuelta al arrancar (Render o LAN)."""
    global _url_servidor_activa
    limpia = _normalizar_url_servidor(nueva_url or "")
    _url_servidor_activa = limpia or None
    return obtener_url_servidor()


def obtener_url_servidor() -> str:
    """Retorna la URL activa en memoria, la guardada en evidens_config.json o Render."""
    if _url_servidor_activa:
        return _url_servidor_activa
    guardada = obtener_url_guardada()
    return guardada if guardada else DEFAULT_SERVER_URL.rstrip("/")


def guardar_url_servidor(nueva_url: str) -> str:
    """Guarda server_url en evidens_config.json junto al ejecutable y la activa en memoria."""
    limpia = _normalizar_url_servidor(nueva_url)
    if not limpia:
        return obtener_url_servidor()
    ruta_cfg = obtener_directorio_ejecutable() / "evidens_config.json"
    ruta_cfg.write_text(json.dumps({"server_url": limpia}, indent=2), encoding="utf-8")
    return establecer_url_servidor_activa(limpia)


def _obtener_recurso_asset(nombre_archivo: str) -> Path | None:
    """Localiza un recurso en agent/assets/ tanto en fuente como empaquetado en PyInstaller."""
    base_pyinstaller = getattr(sys, "_MEIPASS", None)
    if base_pyinstaller:
        candidato = Path(base_pyinstaller) / "assets" / nombre_archivo
        if candidato.exists():
            return candidato
    candidato_local = Path(__file__).resolve().parent.parent / "assets" / nombre_archivo
    return candidato_local if candidato_local.exists() else None


def obtener_ruta_icono() -> Path | None:
    return _obtener_recurso_asset("evidens.ico")


def obtener_ruta_plantilla_pkt() -> Path | None:
    """Retorna la ruta de assets/plantilla_vacia.pkt si existe como plantilla base."""
    return _obtener_recurso_asset("plantilla_vacia.pkt")


def verificar_pin_docente(pin_ingresado: str | None) -> bool:
    if not pin_ingresado:
        return False
    limpio = pin_ingresado.strip()
    pin_env = os.getenv("EVIDENS_PIN_DOCENTE", "").strip()
    if pin_env:
        return limpio == pin_env
    return hashlib.sha256(limpio.encode("utf-8")).hexdigest() == _PIN_DOCENTE_SHA256


def _es_disco_fijo(letra_unidad: str) -> bool:
    prefijo = letra_unidad.upper().rstrip("\\/")
    try:
        for part in psutil.disk_partitions(all=False):
            disp = part.device.upper().rstrip("\\/")
            opts = part.opts.lower()
            if disp == prefijo:
                return "fixed" in opts and "removable" not in opts and "cdrom" not in opts
    except Exception:
        pass
    return False


def obtener_directorio_base_evidencias() -> Path:
    """Prioriza D:\\ solo si es un disco fijo escribible; si no, usa el Escritorio."""
    candidatos: list[Path] = []
    if _es_disco_fijo("D:"):
        candidatos.append(Path("D:/EVIDENS_Evidencias"))
    for nombre_esc in ("Desktop", "Escritorio"):
        esc = Path.home() / nombre_esc
        if esc.exists():
            candidatos.append(esc / "EVIDENS_Evidencias")
            break
    candidatos.append(Path.home() / "EVIDENS_Evidencias")
    candidatos.append(Path(tempfile.gettempdir()) / "EVIDENS_Evidencias")

    for ruta in candidatos:
        try:
            ruta.mkdir(parents=True, exist_ok=True)
            return ruta
        except OSError:
            continue
    return Path(".")


def obtener_archivo_sesion_activa() -> Path:
    return obtener_directorio_base_evidencias() / "sesion_en_curso.json"
