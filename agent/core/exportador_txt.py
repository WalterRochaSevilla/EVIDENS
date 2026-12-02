"""Generación de reportes legibles (.txt): cronología completa y comandos por dispositivo."""

from pathlib import Path
from typing import Any


def exportar_reportes_txt(carpeta_estudiante: Path, evidencia: dict[str, Any]) -> tuple[Path, Path]:
    """Genera cronologia_completa.txt (ventanas, alertas y CLI) y comandos_por_dispositivo.txt."""
    meta = evidencia.get("metadata", {})
    integ = evidencia.get("integridad", {})
    encabezado = [
        "================================================================",
        f"EVIDENS - ESTUDIANTE : {meta.get('estudiante', '')}",
        f"ESTACIÓN (MAC)       : {meta.get('station_mac', '')}",
        f"ESTADO DE CIERRE     : {meta.get('estado_sesion', '')}",
        f"FECHA DE ENTREGA     : {meta.get('fecha_entrega', '')}",
        f"FIRMA JSON (SHA-256) : {integ.get('sha256_json', '')}",
        "================================================================",
        "",
    ]

    lineas_crono = list(encabezado) + ["--- CRONOLOGÍA GENERAL (VENTANAS, ALERTAS Y CLI) ---", ""]
    for item in evidencia.get("cronologia", []):
        hora = item.get("hora", "--:--:--")
        tipo = str(item.get("tipo", "")).upper()
        if tipo == "VENTANA":
            lineas_crono.append(f"[{hora}] [VENTANA] ({item.get('seg', 0)}s) {item.get('proceso', '')} -> {item.get('ventana', '')}")
        elif tipo == "ALERTA":
            lineas_crono.append(f"[{hora}] [⚠ ALERTA] {item.get('motivo', '')} | {item.get('proceso', '')} | {item.get('ventana', '')} (clip: {item.get('clip', 'sin_clip')})")
        else:
            orig = f" ({item['origen']})" if item.get("origen") else ""
            lineas_crono.append(f"[{hora}] [CLI] [{item.get('equipo', '')}] {item.get('cmd', '')}{orig}")

    ruta_crono = carpeta_estudiante / "cronologia_completa.txt"
    ruta_crono.write_text("\n".join(lineas_crono) + "\n", encoding="utf-8")

    lineas_disp = list(encabezado) + ["--- COMANDOS DE CONFIGURACIÓN POR DISPOSITIVO ---", ""]
    dispositivos = evidencia.get("dispositivos", {})
    if not dispositivos:
        lineas_disp.append("(No se registraron comandos CLI en Cisco Packet Tracer)")
    else:
        for nombre_disp, comandos in dispositivos.items():
            lineas_disp.append(f"=== {nombre_disp} ===")
            lineas_disp.extend(f"  {cmd}" for cmd in comandos)
            lineas_disp.append("")

    archivos_pkt = evidencia.get("archivos_pkt", [])
    lineas_disp.append("--- ARCHIVOS .PKT RECOLECTADOS ---")
    if archivos_pkt:
        lineas_disp.extend(f"  • {p} (SHA-256: {integ.get('sha256_pkt', '')[:16]}...)" for p in archivos_pkt)
    else:
        lineas_disp.append("  (Ninguno)")

    ruta_disp = carpeta_estudiante / "comandos_por_dispositivo.txt"
    ruta_disp.write_text("\n".join(lineas_disp) + "\n", encoding="utf-8")
    return ruta_crono, ruta_disp
