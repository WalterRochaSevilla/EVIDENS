"""Hook de teclado para Packet Tracer, escritorios virtuales, portapapeles e intención en RAM."""

import ctypes
import ctypes.wintypes
import threading
import time
from pathlib import Path
from typing import Any

import psutil
from pynput import keyboard

from capture.detector_intencion import (
    DetectorIntencionRAM,
    es_ventana_instrucciones_navegador,
    es_ventana_login_cisco,
    evaluar_intencion_en_titulo_con_detalle,
)
from core.configuracion import (
    PACKET_TRACER_PROCESS_KEYWORDS,
    PALABRAS_ALERTA_VENTANA,
    PROCESOS_ORIGEN_COPIA_PERMITIDOS,
    PROCESOS_PROHIBIDOS,
)

_MAPA_NUMPAD_VK: dict[int, str] = {106: "*", 107: "+", 109: "-", 110: ".", 111: "/"}
_TECLAS_EDICION: tuple[str, ...] = ("enter", "backspace", "space", "tab", "up", "down", "left", "right", "delete", "home", "end")
_VENTANAS_LOGIN_IGNORAR: tuple[str, ...] = ("login", "sign in", "iniciar sesión", "iniciar sesion", "cisco account")
_VENTANAS_ESCRITORIO_VIRTUAL: tuple[str, ...] = ("task view", "vista de tareas")
_NOMBRES_TECLA_WIN: tuple[str, ...] = ("cmd", "cmd_l", "cmd_r")
_NOMBRES_TECLA_CTRL: tuple[str, ...] = ("ctrl", "ctrl_l", "ctrl_r")


def obtener_hwnd_activo() -> int:
    try:
        return int(ctypes.windll.user32.GetForegroundWindow())
    except (AttributeError, OSError):
        return 0


def obtener_titulo_ventana(hwnd: int) -> str:
    if not hwnd:
        return ""
    try:
        longitud = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        if longitud <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(longitud + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buffer, longitud + 1)
        return buffer.value.strip()
    except (AttributeError, OSError):
        return ""


def obtener_proceso_de_ventana(hwnd: int) -> str:
    if not hwnd:
        return ""
    try:
        pid = ctypes.wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return psutil.Process(pid.value).name().lower() if pid.value else ""
    except (psutil.NoSuchProcess, psutil.AccessDenied, AttributeError, OSError):
        return ""


def es_proceso_packet_tracer(nombre_proceso: str) -> bool:
    return any(k in (nombre_proceso or "").lower() for k in PACKET_TRACER_PROCESS_KEYWORDS)


def es_ventana_login_privada(titulo: str) -> bool:
    """Evita registrar credenciales si el estudiante inicia sesión en Cisco NetAcad / Skills for All."""
    t_min = (titulo or "").lower()
    return es_ventana_login_cisco(titulo) or any(clave in t_min for clave in _VENTANAS_LOGIN_IGNORAR)


def es_origen_copia_permitido(proceso_origen: str) -> bool:
    proc = (proceso_origen or "").lower().strip()
    return not proc or any(p in proc for p in PROCESOS_ORIGEN_COPIA_PERMITIDOS)


def _es_instrucciones_word_permitido(
    titulo_min: str, proc_min: str, archivo_permitido: str
) -> bool:
    if not archivo_permitido or proc_min != "winword.exe":
        return False
    ruta = Path(archivo_permitido)
    nombre, base = ruta.name.lower(), ruta.stem.lower()
    return (bool(nombre) and nombre in titulo_min) or (bool(base) and base in titulo_min)


def _es_ventana_permitida_explicita(
    titulo: str, titulo_min: str, proc_min: str, archivo_permitido: str
) -> bool:
    if es_ventana_instrucciones_navegador(titulo) or es_ventana_login_cisco(titulo):
        return True
    return _es_instrucciones_word_permitido(titulo_min, proc_min, archivo_permitido)


def evaluar_alerta_entorno_con_detalle(
    titulo: str,
    proceso: str,
    extras: tuple[str, ...] = (),
    archivo_instrucciones_permitido: str = "",
) -> tuple[str | None, str]:
    """Devuelve (motivo, detalle) evaluando escritorios virtuales, IA, procesos y pestañas."""
    titulo_min, proc_min = (titulo or "").lower(), (proceso or "").lower()
    if _es_ventana_permitida_explicita(titulo, titulo_min, proc_min, archivo_instrucciones_permitido):
        return None, ""
    if any(v in titulo_min for v in _VENTANAS_ESCRITORIO_VIRTUAL):
        return "CAMBIO_ESCRITORIO_VIRTUAL", f"Ventana de escritorios virtuales abierta: «{titulo}»"
    for palabra in PALABRAS_ALERTA_VENTANA + extras:
        clave = palabra.strip().lower()
        if clave and (clave in titulo_min or clave in proc_min):
            return clave.upper(), f"Coincidencia «{clave}» en «{titulo or proceso}»"
    for proc_prohibido in PROCESOS_PROHIBIDOS:
        if proc_prohibido in proc_min:
            return proc_prohibido.removesuffix(".exe").upper(), f"Aplicación restringida abierta: {proceso}"
    return evaluar_intencion_en_titulo_con_detalle(titulo, proceso)


def evaluar_alerta_entorno(
    titulo: str,
    proceso: str,
    extras: tuple[str, ...] = (),
    archivo_instrucciones_permitido: str = "",
) -> str | None:
    """Evalúa IA, nube/redes, escritorios virtuales, procesos prohibidos o términos del docente."""
    motivo, _detalle = evaluar_alerta_entorno_con_detalle(
        titulo, proceso, extras, archivo_instrucciones_permitido
    )
    return motivo


def detectar_atajo_escritorio_virtual(key: Any, win_activo: bool, ctrl_activo: bool) -> str | None:
    """Detecta Win+Tab, Ctrl+Win+D y Ctrl+Win+Izq/Der para escritorios virtuales en Windows."""
    if not win_activo:
        return None
    nombre = str(getattr(key, "name", "") or "").lower()
    vk = getattr(key, "vk", None)
    char = getattr(key, "char", None)
    if nombre == "tab" or vk == 9:
        return "Atajo detectado: Win + Tab (Vista de tareas)"
    if ctrl_activo and (vk == 68 or char in ("d", "D", "\x04")):
        return "Atajo detectado: Ctrl + Win + D (Nuevo escritorio virtual)"
    if ctrl_activo and nombre in ("left", "right"):
        return f"Atajo detectado: Ctrl + Win + {nombre.upper()} (Cambio de escritorio virtual)"
    return None


def _traducir_tecla_segura(key: Any) -> str:
    vk = getattr(key, "vk", None)
    if isinstance(vk, int):
        if 96 <= vk <= 105:
            return str(vk - 96)
        if vk in _MAPA_NUMPAD_VK:
            return _MAPA_NUMPAD_VK[vk]

    char = getattr(key, "char", None)
    if char == "\x03":
        return "[CTRL+C]"
    if char == "\x16":
        return "[CTRL+V]"
    if char is not None:
        return char if ord(char) >= 32 else ""

    nombre = getattr(key, "name", None)
    return f"[{nombre}]" if nombre in _TECLAS_EDICION else ""


class RecolectorTeclado:
    """Registra CLI en Packet Tracer, rastrea portapapeles, escritorios virtuales e intención RAM."""

    def __init__(self) -> None:
        self._listener: keyboard.Listener | None = None
        self._bloqueo = threading.Lock()
        self._eventos: list[dict[str, Any]] = []
        self._pendiente_leer_portapapeles: list[dict[str, Any]] = []
        self._ultimo_origen_copia: dict[str, str] = {"proceso": "", "ventana": ""}
        self._detector_intencion = DetectorIntencionRAM()
        self._alertas_escritorio: list[dict[str, Any]] = []
        self._ultimo_atajo_escritorio_ts: float = 0.0
        self._win_activo = False
        self._ctrl_activo = False
        self._activo = False

    def iniciar(self) -> bool:
        if self._activo:
            return True
        self._activo = True
        self._listener = keyboard.Listener(
            on_press=self._al_presionar_tecla, on_release=self._al_soltar_tecla
        )
        self._listener.daemon = True
        self._listener.start()
        return True

    def detener(self) -> None:
        self._activo = False
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

    def _actualizar_modificador(self, key: Any, presionado: bool) -> None:
        nombre = str(getattr(key, "name", "") or "").lower()
        if nombre in _NOMBRES_TECLA_WIN:
            self._win_activo = presionado
        elif nombre in _NOMBRES_TECLA_CTRL:
            self._ctrl_activo = presionado

    def _al_soltar_tecla(self, key: Any) -> None:
        self._actualizar_modificador(key, False)

    def _registrar_escritorio_virtual_si_aplica(self, key: Any, titulo: str, proceso: str) -> None:
        detalle = detectar_atajo_escritorio_virtual(key, self._win_activo, self._ctrl_activo)
        if not detalle:
            return
        ahora = time.time()
        with self._bloqueo:
            if (ahora - self._ultimo_atajo_escritorio_ts) < 2.0:
                return
            self._ultimo_atajo_escritorio_ts = ahora
            self._alertas_escritorio.append({
                "categoria": "CAMBIO_ESCRITORIO_VIRTUAL",
                "ventana": titulo or "Escritorio de Windows",
                "proceso": proceso or "explorer.exe",
                "detalle": detalle,
            })

    def _al_presionar_tecla(self, key: Any) -> None:
        if not self._activo:
            return
        self._actualizar_modificador(key, True)
        hwnd = obtener_hwnd_activo()
        proceso = obtener_proceso_de_ventana(hwnd)
        titulo = obtener_titulo_ventana(hwnd)
        self._registrar_escritorio_virtual_si_aplica(key, titulo, proceso)

        tecla_str = _traducir_tecla_segura(key)
        if not tecla_str:
            return
        if tecla_str == "[CTRL+C]":
            with self._bloqueo:
                self._ultimo_origen_copia = {"proceso": proceso, "ventana": titulo}

        if not es_proceso_packet_tracer(proceso):
            self._detector_intencion.analizar_tecla(proceso, titulo, tecla_str)
            return
        if es_ventana_login_privada(titulo):
            return

        evento: dict[str, Any] = {
            "timestamp": round(time.time(), 3),
            "ventana": titulo,
            "proceso": proceso,
            "es_packet_tracer": True,
            "tecla": tecla_str,
        }
        with self._bloqueo:
            if tecla_str == "[CTRL+V]":
                evento["origen_copia"] = dict(self._ultimo_origen_copia)
            self._eventos.append(evento)
            if tecla_str in ("[CTRL+C]", "[CTRL+V]"):
                self._pendiente_leer_portapapeles.append(evento)

    def hay_portapapeles_pendiente(self) -> bool:
        with self._bloqueo:
            return bool(self._pendiente_leer_portapapeles)

    def extraer_alertas_intencion_ram(self) -> list[dict[str, Any]]:
        """Devuelve alertas disparadas por intención en RAM y atajos de escritorios virtuales."""
        alertas = self._detector_intencion.extraer_alertas()
        with self._bloqueo:
            if self._alertas_escritorio:
                alertas.extend(self._alertas_escritorio)
                self._alertas_escritorio.clear()
        return alertas

    def resolver_portapapeles_en_hilo_principal(self, texto_portapapeles: str) -> list[dict[str, str]]:
        alertas_pegado: list[dict[str, str]] = []
        with self._bloqueo:
            for ev in self._pendiente_leer_portapapeles:
                ev["portapapeles"] = texto_portapapeles
                if ev.get("tecla") == "[CTRL+V]" and texto_portapapeles.strip():
                    origen = ev.get("origen_copia") or {}
                    proc_origen = str(origen.get("proceso", ""))
                    if not es_origen_copia_permitido(proc_origen):
                        alertas_pegado.append({
                            "proceso_origen": proc_origen,
                            "ventana_origen": str(origen.get("ventana", "")),
                            "ventana_destino": str(ev.get("ventana", "")),
                            "fragmento": texto_portapapeles.strip()[:140],
                        })
            self._pendiente_leer_portapapeles.clear()
        return alertas_pegado

    def extraer_eventos_nuevos(self) -> list[dict[str, Any]]:
        with self._bloqueo:
            nuevos = list(self._eventos)
            self._eventos.clear()
            self._pendiente_leer_portapapeles.clear()
            return nuevos
