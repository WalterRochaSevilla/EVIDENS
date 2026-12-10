"""Pruebas unitarias para clasificador_cli.py (nodos, alias, cronología compacta y pegado)."""

from capture.clasificador_cli import (
    agrupar_evidencia_por_dispositivo,
    extraer_nuevo_hostname,
    identificar_nodo_pt,
)


def test_identificar_nodo_pt_filtra_procesos_y_dialogos() -> None:
    assert identificar_nodo_pt("Router - Wikipedia - Brave", False) is None
    assert identificar_nodo_pt("Save File", True) is None
    assert identificar_nodo_pt("Guardar como", True) is None
    assert identificar_nodo_pt("Cisco Packet Tracer - examen.pkt", True) == "Topología"
    assert identificar_nodo_pt("Router0 - CLI", True) == "Router0"
    assert identificar_nodo_pt("Router0(1)", True) == "Router0(1)"
    assert identificar_nodo_pt("Multilayer Switch0", True) == "Multilayer Switch0"


def test_extraer_nuevo_hostname_variantes() -> None:
    assert extraer_nuevo_hostname("hos R1") == "R1"
    assert extraer_nuevo_hostname("host SW-Core") == "SW-Core"
    assert extraer_nuevo_hostname("hostname R_Sucursal.1") == "R_Sucursal.1"
    assert extraer_nuevo_hostname("enable") is None


def test_agrupar_evidencia_compacta_con_alias_y_cronologia() -> None:
    eventos = [
        {"timestamp": 100.0 + i * 0.1, "ventana": "Router0", "es_packet_tracer": True, "tecla": t}
        for i, t in enumerate(list("hos R1") + ["[enter]"] + list("no sh") + ["[enter]"])
    ]
    ventanas = [
        {"timestamp": 90.0, "hora": "10:00:00", "ventana": "Packet Tracer (Topología)", "proceso": "packettracer.exe", "duracion_seg": 1},
        {"timestamp": 95.0, "hora": "10:00:05", "ventana": "Router0", "proceso": "packettracer.exe", "duracion_seg": 12},
    ]
    alertas = [
        {"timestamp": 96.0, "hora": "10:00:06", "termino_detectado": "GEMINI", "ventana": "Gemini - Brave", "proceso": "brave.exe", "clip_evidencia": "clip_1.mp4"},
    ]

    res = agrupar_evidencia_por_dispositivo(eventos, alertas, ventanas)

    # Estructura compacta sin duplicados
    assert "actividad_ventanas" not in res
    assert "clips_video" not in res
    assert res["alias"] == {"Router0": "R1"}
    assert res["dispositivos"] == {"Router0 (R1)": ["hostname R1", "no shutdown"]}

    # El clic de 1s en Topología se filtra; quedan ventana Router0, alerta y 2 CLI en orden
    tipos = [item["tipo"] for item in res["cronologia"]]
    assert tipos == ["ventana", "alerta", "cli", "cli"]
    assert res["cronologia"][2]["equipo"] == "Router0 (R1)"
    assert res["cronologia"][2]["raw"] == "hos R1"
    assert "origen" not in res["cronologia"][2]


def test_clasificacion_portapapeles_notepad_y_navegador_sospechosos() -> None:
    eventos = [
        {
            "timestamp": 200.0,
            "ventana": "Switch0",
            "es_packet_tracer": True,
            "tecla": "[CTRL+V]",
            "portapapeles": "sw mo tr",
            "origen_copia": {"proceso": "notepad.exe", "ventana": "config.txt - Bloc de notas"},
        },
        {
            "timestamp": 205.0,
            "ventana": "Switch0",
            "es_packet_tracer": True,
            "tecla": "[CTRL+V]",
            "portapapeles": "vlan 10",
            "origen_copia": {"proceso": "packettracer.exe", "ventana": "Switch1"},
        },
    ]

    res = agrupar_evidencia_por_dispositivo(eventos)
    assert res["portapapeles"][0]["clasificacion"] == "ORIGEN_EXTERNO_SOSPECHOSO"
    assert res["portapapeles"][1]["clasificacion"] == "REUTILIZACION_PERMITIDA"
    assert res["dispositivos"]["Switch0"] == ["switchport mode trunk", "vlan 10"]
