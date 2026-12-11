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
_user32.GetWindowThreadProcessId.argtypes = [ctypes.wintypes.HWND, ctypes.POINTER(ctypes.wintypes.DWORD)]
_user32.GetWindowTextLengthW.argtypes = [ctypes.wintypes.HWND]
_user32.GetWindowTextW.argtypes = [ctypes.wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
_user32.ShowWindow.argtypes = [ctypes.wintypes.HWND, ctypes.c_int]
_user32.SetForegroundWindow.argtypes = [ctypes.wintypes.HWND]
_user32.PostMessageW.argtypes = [ctypes.wintypes.HWND, ctypes.c_uint, ctypes.wintypes.WPARAM, ctypes.wintypes.LPARAM]


def _es_pt(nombre: str) -> bool:
    return any(k in (nombre or "").lower() for k in PACKET_TRACER_PROCESS_KEYWORDS)


def _extraer_titulo_si_es_pt(hwnd: int) -> str | None:
    if not _user32.IsWindowVisible(hwnd):
        return None
    pid = ctypes.wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None
    try:
        proc = psutil.Process(pid.value).name().lower()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None
    if not _es_pt(proc):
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


def _enviar_ctrl_s() -> None:
    user32 = ctypes.windll.user32
    user32.keybd_event(_VK_CONTROL, 0, 0, 0)
    user32.keybd_event(_VK_S, 0, 0, 0)
    time.sleep(0.08)
    user32.keybd_event(_VK_S, 0, _KEYEVENTF_KEYUP, 0)
    user32.keybd_event(_VK_CONTROL, 0, _KEYEVENTF_KEYUP, 0)


def _enviar_enter() -> None:
    user32 = ctypes.windll.user32
    user32.keybd_event(_VK_RETURN, 0, 0, 0)
    time.sleep(0.06)
    user32.keybd_event(_VK_RETURN, 0, _KEYEVENTF_KEYUP, 0)


def _hay_packet_tracer_activo() -> bool:
    for p in psutil.process_iter(["name"]):
        if _es_pt(p.info.get("name") or ""):
            return True
    return False


def guardar_y_cerrar_packet_tracer(ruta_pkt: Path | None = None) -> bool:
    """Enfoca Packet Tracer, ejecuta Ctrl+S, espera el guardado y cierra la aplicación."""
    ventanas = _buscar_ventanas_packet_tracer()
    if not ventanas:
        return False

    user32 = ctypes.windll.user32
    hwnd_principal = next(
        (h for h, t in ventanas if "cisco packet tracer" in t.lower()), ventanas[0][0]
    )
    mtime_inicial = ruta_pkt.stat().st_mtime if (ruta_pkt and ruta_pkt.exists()) else 0.0

    try:
        user32.ShowWindow(hwnd_principal, _SW_RESTORE)
        user32.SetForegroundWindow(hwnd_principal)
        time.sleep(0.25)
        _enviar_ctrl_s()

        # Esperar hasta 2 segundos a que el archivo .pkt se escriba en disco
        for _ in range(10):
            time.sleep(0.2)
            if ruta_pkt and ruta_pkt.exists() and ruta_pkt.stat().st_mtime > mtime_inicial:
                break

        # Solicitar cierre ordenado de Packet Tracer
        user32.PostMessageW(hwnd_principal, _WM_CLOSE, 0, 0)
        time.sleep(0.7)

        # Si apareció el diálogo "¿Desea guardar los cambios?", confirmar con Enter
        if _hay_packet_tracer_activo():
            _enviar_enter()
            for _ in range(10):
                time.sleep(0.25)
                if not _hay_packet_tracer_activo():
                    break
        return True
    except Exception:
        return False
