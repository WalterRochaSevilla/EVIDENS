"""Pruebas unitarias para detector_intencion.py y filtros de recolector_teclado.py."""

import types

from capture.detector_intencion import DetectorIntencionRAM, es_navegador, evaluar_intencion_en_titulo
from capture.recolector_teclado import (
    _traducir_tecla_segura,
    es_origen_copia_permitido,
    es_ventana_login_privada,
    evaluar_alerta_entorno,
)


def test_evaluar_intencion_en_titulo_google_y_modo_ia() -> None:
    assert es_navegador("brave.exe") is True
    assert es_navegador("packettracer.exe") is False

    assert evaluar_intencion_en_titulo("haz un vlsm de la red 192.168.0.0 - Buscar con Google - Brave", "brave.exe") == "PROMPT_VLSM_SUBNETEO"
    assert evaluar_intencion_en_titulo("Modo IA - Google - Chrome", "chrome.exe") == "MODO_IA_NAVEGADOR"
    assert evaluar_intencion_en_titulo("como configurar vtp mode server - Edge", "msedge.exe") == "PROMPT_COMANDOS_CISCO"
    assert evaluar_intencion_en_titulo("haz un vlsm", "packettracer.exe") is None


def test_detector_intencion_ram_dispara_y_limpia_buffer() -> None:
    detector = DetectorIntencionRAM(ttl_segundos=10.0)
    # Fuera de navegador no analiza ni dispara
    for c in "haz un vlsm":
        detector.analizar_tecla("packettracer.exe", "Router0", c)
    assert detector.extraer_alertas() == []

    # Dentro de navegador dispara en RAM y borra inmediatamente el texto
    for c in "calculame vlsm":
        detector.analizar_tecla("brave.exe", "Nueva pestaña - Brave", c)
    alertas = detector.extraer_alertas()
    assert len(alertas) == 1
    assert alertas[0]["proceso"] == "brave.exe"
    assert alertas[0]["categoria"] in ("PROMPT_SOLICITUD_IA", "PROMPT_VLSM_SUBNETEO")


def test_privacidad_login_origen_copia_y_alertas_entorno() -> None:
    assert es_ventana_login_privada("Cisco Networking Academy - Login") is True
    assert es_ventana_login_privada("Skills for All - Sign In") is True
    assert es_ventana_login_privada("Router0") is False

    assert es_origen_copia_permitido("packettracer.exe") is True
    assert es_origen_copia_permitido("notepad.exe") is False
    assert es_origen_copia_permitido("brave.exe") is False

    assert evaluar_alerta_entorno("Sin título: Bloc de notas", "notepad.exe") == "BLOC DE NOTAS"
    assert evaluar_alerta_entorno("titulacion - Antigravity IDE", "antigravity ide.exe") == "ANTIGRAVITY"
    assert evaluar_alerta_entorno("Mi unidad - Google Drive - Chrome", "chrome.exe") == "GOOGLE DRIVE"
    assert evaluar_alerta_entorno("MEGA - Descarga - Brave", "brave.exe") == "MEGA.NZ" or evaluar_alerta_entorno("mega.nz - Brave", "brave.exe") == "MEGA.NZ"
    assert evaluar_alerta_entorno("MediaFire - Brave", "brave.exe") == "MEDIAFIRE"
    assert evaluar_alerta_entorno("Facebook - Brave", "brave.exe") == "FACEBOOK"
    assert evaluar_alerta_entorno("Instagram - Chrome", "chrome.exe") == "INSTAGRAM"
    assert evaluar_alerta_entorno("Qwen Chat - Brave", "brave.exe", extras=("qwen",)) == "QWEN"
    assert evaluar_alerta_entorno("Ventana", "taskmgr.exe") == "TASKMGR"


def test_traducir_tecla_segura_numpad_y_control_ascii() -> None:
    assert _traducir_tecla_segura(types.SimpleNamespace(char=None, vk=96)) == "0"
    assert _traducir_tecla_segura(types.SimpleNamespace(char=None, vk=111)) == "/"
    assert _traducir_tecla_segura(types.SimpleNamespace(char="\x03", vk=None)) == "[CTRL+C]"
    assert _traducir_tecla_segura(types.SimpleNamespace(char="\x16", vk=None)) == "[CTRL+V]"
    assert _traducir_tecla_segura(types.SimpleNamespace(char="\x12", vk=None)) == ""
    assert _traducir_tecla_segura(types.SimpleNamespace(char=None, vk=None, name="up")) == "[up]"


def test_excepcion_puntual_winword_solo_instrucciones_descargadas() -> None:
    archivo = "Evaluacion_Parcial_1.docx"
    assert evaluar_alerta_entorno("Evaluacion_Parcial_1.docx - Word", "winword.exe", (), archivo) is None
    assert evaluar_alerta_entorno("Evaluacion_Parcial_1 - Word", "winword.exe", (), archivo) is None
    assert evaluar_alerta_entorno("Apuntes_Redes.docx - Word", "winword.exe", (), archivo) == "WINWORD"
    assert evaluar_alerta_entorno("Documento1 - Word", "winword.exe", (), "") == "WINWORD"
