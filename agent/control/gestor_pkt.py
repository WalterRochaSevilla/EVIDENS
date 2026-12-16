"""Guardado automático (Ctrl+S), transferencia de foco Win32 y cierre seguro de Packet Tracer."""

import ctypes
import ctypes.wintypes
import re
import time
from pathlib import Path

import psutil

from core.configuracion import PACKET_TRACER_PROCESS_KEYWORDS

_WM_CLOSE = 0x0010
_SW_RESTORE = 9
_VK_CONTROL = 0x11
_VK_S = 0x53
_VK_RETURN = 0x0D
_KEYEVENTF_KEYUP = 0x0002
_KEYEVENTF_UNICODE = 0x0004
_INPUT_KEYBOARD = 1

_DIALOGOS_INCOMPATIBILIDAD = (
    "incompatible",
    "newer version",
    "version",
    "versión",
    "cannot open",
    "no se puede abrir",
)
_DIALOGOS_GUARDAR = ("save file", "save as", "guardar como", "guardar")
_DIALOGOS_CONFIRMAR_CIERRE = ("save changes", "guardar cambios", "packet tracer")
_VERSION_RUTA_RE = re.compile(r"(\d+\.\d+(?:\.\d+)?)")

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32
_user32.IsWindowVisible.argtypes = [ctypes.wintypes.HWND]
_user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
_user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
_user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
_user32.ShowWindow.argtypes = [ctypes.wintypes.HWND, ctypes.c_int]
_user32.BringWindowToTop.argtypes = [ctypes.wintypes.HWND]
_user32.SetForegroundWindow.argtypes = [ctypes.wintypes.HWND]
_user32.AttachThreadInput.argtypes = [ctypes.wintypes.DWORD, ctypes.wintypes.DWORD, ctypes.wintypes.BOOL]
_user32.PostMessageW.argtypes = [ctypes.wintypes.HWND, ctypes.c_uint, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.wintypes.WORD),
        ("wScan", ctypes.wintypes.WORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.wintypes.DWORD), ("union", _INPUT_UNION)]


def _es_pt(nombre: str) -> bool:
    return any(k in (nombre or "").lower() for k in PACKET_TRACER_PROCESS_KEYWORDS)


def _obtener_proceso_hwnd(hwnd: int) -> str:
    if not hwnd:
        return ""
    pid = ctypes.wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    try:
        return psutil.Process(pid.value).name().lower()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return ""


def ventana_activa_es_packet_tracer() -> bool:
    """Verifica con Win32 (GetForegroundWindow + PID) que el foco pertenezca a Packet Tracer."""
    hwnd_activo = int(_user32.GetForegroundWindow() or 0)
    return _es_pt(_obtener_proceso_hwnd(hwnd_activo))


def _extraer_titulo_si_es_pt(hwnd: int) -> str | None:
    if not _user32.IsWindowVisible(hwnd) or not _es_pt(_obtener_proceso_hwnd(hwnd)):
        return None
    largo = _user32.GetWindowTextLengthW(hwnd)
    if largo <= 0:
        return None
    buf = ctypes.create_unicode_buffer(largo + 1)
    _user32.GetWindowTextW(hwnd, buf, largo + 1)
    return buf.value.strip()


def _buscar_ventanas_packet_tracer() -> list[tuple[int, str]]:
    resultados: list[tuple[int, str]] = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

    def _callback(hwnd: int, _lparam: int) -> bool:
        titulo = _extraer_titulo_si_es_pt(hwnd)
        if titulo:
            resultados.append((int(hwnd), titulo))
        return True

    _user32.EnumWindows(enum_proc(_callback), 0)
    return resultados


def localizar_ventana_principal_pt(ventanas: list[tuple[int, str]]) -> tuple[int, str] | None:
    """Localiza específicamente la ventana principal (título iniciando con Cisco Packet Tracer)."""
    for hwnd, titulo in ventanas:
        if titulo.strip().lower().startswith("cisco packet tracer"):
            return hwnd, titulo
    return None


def packet_tracer_esta_abierto() -> bool:
    return bool(_buscar_ventanas_packet_tracer())


def _localizar_exe_packet_tracer() -> Path | None:
    for proc in psutil.process_iter(["name", "exe"]):
        if _es_pt(proc.info.get("name") or "") and proc.info.get("exe"):
            ruta = Path(str(proc.info["exe"]))
            if ruta.exists():
                return ruta
    for base in (Path("C:/Program Files"), Path("C:/Program Files (x86)")):
        if not base.exists():
            continue
        for carpeta in sorted(base.glob("Cisco Packet Tracer*"), reverse=True):
            candidato = carpeta / "bin" / "PacketTracer.exe"
            if candidato.exists():
                return candidato
    return None


def _leer_version_archivo_win32(ruta: Path) -> str:
    try:
        import win32api  # type: ignore[import-untyped]
        info = win32api.GetFileVersionInfo(str(ruta), "\\")
        ms, ls = info["FileVersionMS"], info["FileVersionLS"]
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        match = _VERSION_RUTA_RE.search(str(ruta.parent.parent.name))
        return match.group(1) if match else ""


def obtener_version_packet_tracer() -> str:
    try:
        ruta = _localizar_exe_packet_tracer()
        return _leer_version_archivo_win32(ruta) if ruta else ""
    except Exception:
        return ""


def _es_titulo_sin_archivo(titulo: str) -> bool:
    t = titulo.strip().lower()
    return t == "cisco packet tracer" or any(k in t for k in ("untitled", "sin título", "sin titulo"))


def _es_dialogo_incompatibilidad(titulo: str) -> bool:
    t = titulo.strip().lower()
    return any(k in t for k in _DIALOGOS_INCOMPATIBILIDAD)


def _es_dialogo_guardar(titulo: str) -> bool:
    t = titulo.strip().lower()
    return any(k in t for k in _DIALOGOS_GUARDAR)


def inspeccionar_compatibilidad_packet_tracer(
    ruta_pkt_esperado: Path | None = None,
) -> dict[str, str] | None:
    ventanas = _buscar_ventanas_packet_tracer()
    if not ventanas:
        return None
    for _hwnd, titulo in ventanas:
        if _es_dialogo_incompatibilidad(titulo):
            ver = obtener_version_packet_tracer() or "no detectada"
            return {
                "motivo": "PT_VERSION_INCOMPATIBLE",
                "ventana": titulo,
                "detalle": f"Diálogo «{titulo}» detectado al abrir topología | Packet Tracer local: v{ver}",
            }
    if ruta_pkt_esperado is not None:
        principal = localizar_ventana_principal_pt(ventanas)
        if principal and _es_titulo_sin_archivo(principal[1]):
            ver = obtener_version_packet_tracer() or "no detectada"
            return {
                "motivo": "PT_VERSION_INCOMPATIBLE",
                "ventana": principal[1],
                "detalle": (
                    f"Packet Tracer abrió sin archivo asignado ({ruta_pkt_esperado.name}) "
                    f"| Versión PT local: v{ver}"
                ),
            }
    return None


def _adjuntar_hilos_y_enfocar(hwnd: int) -> None:
    attach = getattr(_user32, "AttachThreadInput", None)
    get_tid = getattr(_user32, "GetWindowThreadProcessId", None)
    get_cur = getattr(_kernel32, "GetCurrentThreadId", None)
    fg_hwnd = int(_user32.GetForegroundWindow() or 0)
    fg_tid = int(get_tid(fg_hwnd, None) or 0) if (attach and get_tid and fg_hwnd) else 0
    pt_tid = int(get_tid(hwnd, None) or 0) if (attach and get_tid) else 0
    cur_tid = int(get_cur() or 0) if (attach and get_cur) else 0

    adj_cur = bool(attach and cur_tid and pt_tid and cur_tid != pt_tid and attach(cur_tid, pt_tid, True))
    adj_fg = bool(attach and fg_tid and pt_tid and fg_tid not in (pt_tid, cur_tid) and attach(fg_tid, pt_tid, True))
    try:
        _user32.ShowWindow(hwnd, _SW_RESTORE)
        _user32.BringWindowToTop(hwnd)
        _user32.SetForegroundWindow(hwnd)
    finally:
        if adj_fg and attach:
            attach(fg_tid, pt_tid, False)
        if adj_cur and attach:
            attach(cur_tid, pt_tid, False)


def _enfocar_packet_tracer(hwnd: int, intentos: int = 5, pausa: float = 0.25) -> bool:
    """Transfiere el foco Win32 a Packet Tracer con AttachThreadInput y hasta 5 reintentos."""
    for _ in range(intentos):
        _adjuntar_hilos_y_enfocar(hwnd)
        time.sleep(pausa)
        if ventana_activa_es_packet_tracer():
            return True
    return False


def _enviar_ctrl_s() -> None:
    _user32.keybd_event(_VK_CONTROL, 0, 0, 0)
    _user32.keybd_event(_VK_S, 0, 0, 0)
    time.sleep(0.08)
    _user32.keybd_event(_VK_S, 0, _KEYEVENTF_KEYUP, 0)
    _user32.keybd_event(_VK_CONTROL, 0, _KEYEVENTF_KEYUP, 0)


def _enviar_enter() -> None:
    _user32.keybd_event(_VK_RETURN, 0, 0, 0)
    time.sleep(0.06)
    _user32.keybd_event(_VK_RETURN, 0, _KEYEVENTF_KEYUP, 0)


def _escribir_ruta_unicode(texto: str) -> None:
    for ch in texto:
        code = ord(ch)
        down = _INPUT(_INPUT_KEYBOARD, _INPUT_UNION(ki=_KEYBDINPUT(0, code, _KEYEVENTF_UNICODE, 0, None)))
        up = _INPUT(_INPUT_KEYBOARD, _INPUT_UNION(ki=_KEYBDINPUT(0, code, _KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP, 0, None)))
        arr = (_INPUT * 2)(down, up)
        _user32.SendInput(2, ctypes.byref(arr), ctypes.sizeof(_INPUT))


def _completar_dialogo_guardar_si_aparece(ruta_pkt: Path | None) -> bool:
    if ruta_pkt is None:
        return False
    time.sleep(0.35)
    ventanas = _buscar_ventanas_packet_tracer()
    if not any(_es_dialogo_guardar(t) for _h, t in ventanas) or not ventana_activa_es_packet_tracer():
        return False
    _escribir_ruta_unicode(str(ruta_pkt.resolve()))
    time.sleep(0.1)
    _enviar_enter()
    time.sleep(0.25)
    if any(_es_dialogo_guardar(t) for _h, t in _buscar_ventanas_packet_tracer()) and ventana_activa_es_packet_tracer():
        _enviar_enter()
    return True


def _hay_packet_tracer_activo() -> bool:
    return any(_es_pt(p.info.get("name") or "") for p in psutil.process_iter(["name"]))


def _esperar_escritura_pkt(ruta_pkt: Path | None, mtime_inicial: float) -> bool:
    if not ruta_pkt:
        return True
    for _ in range(10):
        time.sleep(0.2)
        if ruta_pkt.exists() and ruta_pkt.stat().st_size > 0 and ruta_pkt.stat().st_mtime > mtime_inicial:
            return True
    return False


def _cerrar_y_confirmar_si_enfocado(hwnd_principal: int, ruta_pkt: Path | None = None) -> None:
    _user32.PostMessageW(hwnd_principal, _WM_CLOSE, 0, 0)
    time.sleep(0.6)
    if not _hay_packet_tracer_activo():
        return
    if not ventana_activa_es_packet_tracer():
        _enfocar_packet_tracer(hwnd_principal, intentos=2, pausa=0.2)
    if _hay_packet_tracer_activo() and ventana_activa_es_packet_tracer():
        _enviar_enter()
        _completar_dialogo_guardar_si_aparece(ruta_pkt)
        for _ in range(10):
            time.sleep(0.25)
            if not _hay_packet_tracer_activo():
                return


def _validar_pkt_final(
    ruta_pkt: Path | None, mtime_modificado: bool, incompat: dict[str, str] | None
) -> bool:
    if ruta_pkt is None:
        return True
    if not ruta_pkt.exists() or ruta_pkt.stat().st_size <= 0:
        return False
    if incompat is not None and not mtime_modificado:
        return False
    return True


def guardar_y_cerrar_packet_tracer_con_estado(ruta_pkt: Path | None = None) -> tuple[bool, str]:
    """Localiza la ventana principal de PT, transfiere el foco, ejecuta Ctrl+S y cierra seguro."""
    ventanas = _buscar_ventanas_packet_tracer()
    principal = localizar_ventana_principal_pt(ventanas)
    if principal is None:
        return False, "No se encontró la ventana principal de Cisco Packet Tracer abierta."

    hwnd_principal, _titulo = principal
    incompat = inspeccionar_compatibilidad_packet_tracer(ruta_pkt)
    mtime_inicial = ruta_pkt.stat().st_mtime if (ruta_pkt and ruta_pkt.exists()) else 0.0

    try:
        if not _enfocar_packet_tracer(hwnd_principal) or not ventana_activa_es_packet_tracer():
            return False, "No se pudo transferir el foco a Cisco Packet Tracer tras 5 intentos."
        _enviar_ctrl_s()
        _completar_dialogo_guardar_si_aparece(ruta_pkt)
        mtime_cambio = _esperar_escritura_pkt(ruta_pkt, mtime_inicial)
        _cerrar_y_confirmar_si_enfocado(hwnd_principal, ruta_pkt)
        if ruta_pkt and not mtime_cambio and ruta_pkt.exists() and ruta_pkt.stat().st_mtime > mtime_inicial:
            mtime_cambio = True
        if not _validar_pkt_final(ruta_pkt, mtime_cambio, incompat):
            extra = f" ({incompat['detalle']})" if incompat else ""
            nombre = ruta_pkt.name if ruta_pkt else "archivo .pkt"
            return False, f"No se verificó un archivo válido en {nombre} tras guardar{extra}."
        return True, ""
    except Exception as exc:
        return False, f"Error al guardar/cerrar Packet Tracer: {exc}"


def guardar_y_cerrar_packet_tracer(ruta_pkt: Path | None = None) -> bool:
    ok, _detalle = guardar_y_cerrar_packet_tracer_con_estado(ruta_pkt)
    return ok
