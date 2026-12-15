"""Guardado automático (Ctrl+S) y cierre seguro de Cisco Packet Tracer al terminar el examen."""

import ctypes
import ctypes.wintypes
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

_user32 = ctypes.windll.user32
_user32.IsWindowVisible.argtypes = [ctypes.wintypes.HWND]
_user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD)]
_user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
_user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
_user32.ShowWindow.argtypes = [ctypes.wintypes.HWND, ctypes.c_int]
_user32.BringWindowToTop.argtypes = [ctypes.wintypes.HWND]
_user32.SetForegroundWindow.argtypes = [ctypes.wintypes.HWND]
_user32.PostMessageW.argtypes = [ctypes.wintypes.HWND, ctypes.c_uint, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]


def _es_pt(nombre: str) -> bool:
    return any(k in (nombre or "").lower() for k in PACKET_TRACER_PROCESS_KEYWORDS)


def _obtener_proceso_hwnd(hwnd: int) -> str:
    """Devuelve el nombre del proceso (en minúsculas) propietario del HWND dado."""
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
    """Retorna [(hwnd, titulo)] de las ventanas visibles pertenecientes a Packet Tracer."""
    resultados: list[tuple[int, str]] = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)

    def _callback(hwnd: int, _lparam: int) -> bool:
        titulo = _extraer_titulo_si_es_pt(hwnd)
        if titulo:
            resultados.append((int(hwnd), titulo))
        return True

    _user32.EnumWindows(enum_proc(_callback), 0)
    return resultados


def packet_tracer_esta_abierto() -> bool:
    """Retorna True si existe al menos una ventana visible de Cisco Packet Tracer."""
    return bool(_buscar_ventanas_packet_tracer())


def _enfocar_packet_tracer(hwnd: int, intentos: int = 3, pausa: float = 0.3) -> bool:
    """Intenta traer Packet Tracer al frente hasta N veces y confirma el foco real."""
    for _ in range(intentos):
        _user32.ShowWindow(hwnd, _SW_RESTORE)
        _user32.BringWindowToTop(hwnd)
        _user32.SetForegroundWindow(hwnd)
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


def _hay_packet_tracer_activo() -> bool:
    return any(_es_pt(p.info.get("name") or "") for p in psutil.process_iter(["name"]))


def _esperar_escritura_pkt(ruta_pkt: Path | None, mtime_inicial: float) -> None:
    if not ruta_pkt:
        return
    for _ in range(10):
        time.sleep(0.2)
        if ruta_pkt.exists() and ruta_pkt.stat().st_mtime > mtime_inicial:
            return


def _cerrar_y_confirmar_si_enfocado(hwnd_principal: int) -> None:
    _user32.PostMessageW(hwnd_principal, _WM_CLOSE, 0, 0)
    time.sleep(0.7)
    if _hay_packet_tracer_activo() and ventana_activa_es_packet_tracer():
        _enviar_enter()
        for _ in range(10):
            time.sleep(0.25)
            if not _hay_packet_tracer_activo():
                return


def guardar_y_cerrar_packet_tracer(ruta_pkt: Path | None = None) -> bool:
    """Enfoca Packet Tracer verificando foco real, ejecuta Ctrl+S y cierra de forma segura."""
    ventanas = _buscar_ventanas_packet_tracer()
    if not ventanas:
        return False

    hwnd_principal = next(
        (h for h, t in ventanas if "cisco packet tracer" in t.lower()), ventanas[0][0]
    )
    mtime_inicial = ruta_pkt.stat().st_mtime if (ruta_pkt and ruta_pkt.exists()) else 0.0

    try:
        if not _enfocar_packet_tracer(hwnd_principal):
            return False
        if not ventana_activa_es_packet_tracer():
            return False
        _enviar_ctrl_s()
        _esperar_escritura_pkt(ruta_pkt, mtime_inicial)
        _cerrar_y_confirmar_si_enfocado(hwnd_principal)
        return True
    except Exception:
        return False
