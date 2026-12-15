"""Clasificador CLI v2 compacto: cronología sin duplicados (ventanas, alertas, CLI) y dispositivos."""

import re
import time
from typing import Any

from capture.normalizador_ios import EditorLineaCLI, normalizar_comando_ios
from capture.recolector_teclado import es_origen_copia_permitido

_CTRL_C = "[CTRL+C]"
_CTRL_V = "[CTRL+V]"

PATRON_VENTANA_DISPOSITIVO = re.compile(
    r"^\s*((?:Multilayer Switch|Router|Switch|Server|Laptop|PC)\s*\d*(?:\(\d+\))?)"
    r"(?:\s*-\s*.*)?$",
    re.IGNORECASE,
)
PATRON_COMANDO_HOSTNAME = re.compile(r"^\s*hos(?:t(?:name)?)?\s+([\w.-]+)\s*$", re.IGNORECASE)
_VENTANAS_DIALOGO_IGNORAR = (
    "save file", "open file", "guardar", "abrir", "print", "preferences", "options",
)


def identificar_nodo_pt(titulo_ventana: str, es_pt: bool) -> str | None:
    """Identifica el nodo solo si el proceso es Packet Tracer; ignora cuadros de diálogo."""
    if not es_pt:
        return None
    limpio = (titulo_ventana or "").strip()
    if not limpio:
        return None
    limpio_min = limpio.lower()
    if any(limpio_min.startswith(d) for d in _VENTANAS_DIALOGO_IGNORAR):
        return None
    if limpio_min.startswith("cisco packet tracer"):
        return "Topología"
    coincidencia = PATRON_VENTANA_DISPOSITIVO.match(limpio)
    return coincidencia.group(1).strip() if coincidencia else limpio


def extraer_nuevo_hostname(comando: str) -> str | None:
    coincidencia = PATRON_COMANDO_HOSTNAME.match(comando.strip())
    return coincidencia.group(1) if coincidencia else None


def _procesar_portapapeles(
    ev: dict[str, Any],
    entradas: list[dict[str, Any]],
    portapapeles_log: list[dict[str, Any]],
) -> None:
    tecla = str(ev.get("tecla", ""))
    texto_clip = str(ev.get("portapapeles", "")).strip()
    ventana = str(ev.get("ventana", "")) or "SIN_VENTANA"
    es_pt = bool(ev.get("es_packet_tracer", False))
    ts = float(ev.get("timestamp", 0.0))
    origen = ev.get("origen_copia") or {}
    proc_origen = str(origen.get("proceso", ""))

    clasif = "REUTILIZACION_PERMITIDA"
    if tecla == _CTRL_V and texto_clip and not es_origen_copia_permitido(proc_origen):
        clasif = "ORIGEN_EXTERNO_SOSPECHOSO"

    portapapeles_log.append({
        "hora": time.strftime("%H:%M:%S", time.localtime(ts)) if ts else "",
        "accion": tecla, "destino": ventana, "origen": proc_origen or "packettracer",
        "clasificacion": clasif, "contenido": texto_clip[:200] if texto_clip else "[Objeto de topología]",
    })
    if tecla == _CTRL_V and texto_clip:
        etiqueta = f"pegado_{proc_origen or 'local'}"
        for linea in texto_clip.splitlines():
            if linea.strip():
                entradas.append({"ts": ts, "ventana": ventana, "es_pt": es_pt, "origen": etiqueta, "texto": linea.strip()})


def _reconstruir_entradas_cli(eventos: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    editores: dict[str, tuple[bool, EditorLineaCLI]] = {}
    entradas: list[dict[str, Any]] = []
    portapapeles_log: list[dict[str, Any]] = []

    for ev in sorted(eventos, key=lambda x: x.get("timestamp", 0.0)):
        ventana = str(ev.get("ventana", "")).strip() or "SIN_VENTANA"
        es_pt = bool(ev.get("es_packet_tracer", False))
        tecla = str(ev.get("tecla", ""))
        ts = float(ev.get("timestamp", 0.0))

        if tecla in (_CTRL_C, _CTRL_V):
            _procesar_portapapeles(ev, entradas, portapapeles_log)
            continue

        _, editor = editores.setdefault(ventana, (es_pt, EditorLineaCLI()))
        resultado = editor.procesar_tecla(tecla)
        if resultado:
            entradas.append({"ts": ts, "ventana": ventana, "es_pt": es_pt, "origen": resultado[0], "texto": resultado[1]})

    for ventana, (es_pt, editor) in editores.items():
        resto = "".join(editor.chars).strip()
        if resto:
            entradas.append({"ts": time.time(), "ventana": ventana, "es_pt": es_pt, "origen": "teclado", "texto": resto})
    return entradas, portapapeles_log


def _procesar_nodos_y_cli(
    entradas: list[dict[str, Any]],
) -> tuple[dict[str, str], dict[str, list[str]], list[tuple[float, dict[str, Any]]]]:
    alias_hostname: dict[str, str] = {}
    comandos_por_nodo: dict[str, list[str]] = {}
    eventos_cli: list[tuple[float, dict[str, Any]]] = []

    for item in entradas:
        nodo = identificar_nodo_pt(item["ventana"], item["es_pt"])
        if not nodo or nodo == "Topología":
            continue
        cmd_raw = item["texto"]
        cmd_norm = normalizar_comando_ios(cmd_raw)
        nuevo_alias = extraer_nuevo_hostname(cmd_raw)
        if nuevo_alias:
            alias_hostname[nodo] = nuevo_alias
        comandos_por_nodo.setdefault(nodo, []).append(cmd_norm)
        reg: dict[str, Any] = {
            "tipo": "cli", "nodo_base": nodo, "cmd": cmd_norm,
            "hora": time.strftime("%H:%M:%S", time.localtime(item["ts"])) if item["ts"] else "",
        }
        if cmd_raw != cmd_norm:
            reg["raw"] = cmd_raw
        if item["origen"] != "teclado":
            reg["origen"] = item["origen"]
        eventos_cli.append((item["ts"], reg))
    return alias_hostname, comandos_por_nodo, eventos_cli


def _eventos_entorno_cronologia(
    historial_ventanas: list[dict[str, Any]], alertas_ventana: list[dict[str, Any]]
) -> list[tuple[float, dict[str, Any]]]:
    salida: list[tuple[float, dict[str, Any]]] = []
    for v in historial_ventanas:
        if v.get("ventana") == "Packet Tracer (Topología)" and int(v.get("duracion_seg", 0)) <= 1:
            continue
        salida.append((float(v.get("timestamp", 0.0)), {
            "tipo": "ventana", "hora": v.get("hora", ""), "ventana": v.get("ventana", ""),
            "proceso": v.get("proceso", ""), "seg": int(v.get("duracion_seg", 1)),
        }))
    for al in alertas_ventana:
        reg_al: dict[str, Any] = {
            "tipo": "alerta", "hora": al.get("hora", ""), "motivo": al.get("termino_detectado", ""),
            "ventana": al.get("ventana", ""), "proceso": al.get("proceso", ""), "clip": al.get("clip_evidencia", "sin_clip"),
        }
        if al.get("detalle"):
            reg_al["detalle"] = str(al["detalle"])
        salida.append((float(al.get("timestamp", 0.0)), reg_al))
    return salida


def agrupar_evidencia_por_dispositivo(
    eventos: list[dict[str, Any]],
    alertas_ventana: list[dict[str, Any]] | None = None,
    historial_ventanas: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Construye un JSON compacto para JSONB sin duplicar actividad_ventanas ni clips."""
    alertas = alertas_ventana or []
    ventanas = historial_ventanas or []
    entradas, portapapeles_log = _reconstruir_entradas_cli(eventos)
    alias_hostname, comandos_por_nodo, eventos_cli = _procesar_nodos_y_cli(entradas)
    eventos_crono = eventos_cli + _eventos_entorno_cronologia(ventanas, alertas)

    cronologia: list[dict[str, Any]] = []
    for _, ev_c in sorted(eventos_crono, key=lambda x: x[0]):
        if ev_c["tipo"] == "cli":
            nb = ev_c.pop("nodo_base")
            ev_c["equipo"] = f"{nb} ({alias_hostname[nb]})" if nb in alias_hostname else nb
        cronologia.append(ev_c)

    dispositivos = {
        f"{n} ({alias_hostname[n]})" if n in alias_hostname else n: cmds
        for n, cmds in comandos_por_nodo.items()
    }
    res: dict[str, Any] = {
        "dispositivos": dispositivos,
        "cronologia": cronologia,
        "alertas": [
            {
                "hora": a.get("hora", ""), "motivo": a.get("termino_detectado", ""),
                "proceso": a.get("proceso", ""), "ventana": a.get("ventana", ""),
                "clip": a.get("clip_evidencia", "sin_clip"),
                **({"detalle": str(a["detalle"])} if a.get("detalle") else {}),
            }
            for a in alertas
        ],
    }
    if alias_hostname:
        res["alias"] = alias_hostname
    if portapapeles_log:
        res["portapapeles"] = portapapeles_log
    return res
