"""Pruebas unitarias para módulos de control (hosts, MAC, USB y procesos remotos)."""

import types
from pathlib import Path

from control import administrador_hosts, monitor_procesos, monitor_usb, validador_mac


def test_bloqueo_y_restauracion_hosts_idempotente(tmp_path: Path, monkeypatch) -> None:
    hosts_falso = tmp_path / "hosts"
    hosts_falso.write_text("127.0.0.1 localhost\r\n", encoding="utf-8")

    monkeypatch.setattr(administrador_hosts, "HOSTS_FILE_PATH", hosts_falso)
    monkeypatch.setattr(administrador_hosts, "es_administrador", lambda: True)
    monkeypatch.setattr(administrador_hosts, "vaciar_cache_dns", lambda: None)

    assert administrador_hosts.hosts_estan_bloqueados() is False
    assert administrador_hosts.aplicar_bloqueo(["chatgpt.com", "www.chatgpt.com"]) is True
    assert administrador_hosts.hosts_estan_bloqueados() is True

    # Aplicar dos veces no duplica las marcas EVIDENS
    assert administrador_hosts.aplicar_bloqueo(["chatgpt.com"]) is True
    contenido = hosts_falso.read_text(encoding="utf-8")
    assert contenido.count("INICIO BLOQUEO EVIDENS") == 1
    assert "127.0.0.1 chatgpt.com" in contenido
    assert "::1 www.chatgpt.com" in contenido

    assert administrador_hosts.restaurar_hosts() is True
    assert administrador_hosts.hosts_estan_bloqueados() is False
    assert "127.0.0.1 localhost" in hosts_falso.read_text(encoding="utf-8")


def test_bloqueo_hosts_sin_admin_devuelve_false(monkeypatch) -> None:
    monkeypatch.setattr(administrador_hosts, "es_administrador", lambda: False)
    assert administrador_hosts.aplicar_bloqueo(["chatgpt.com"]) is False
    assert administrador_hosts.restaurar_hosts() is False


def test_validador_mac_normalizacion_y_autorizacion(monkeypatch) -> None:
    assert validador_mac.formatear_mac("f8-5e-a0-64-0f-46") == "F8:5E:A0:64:0F:46"
    assert validador_mac.formatear_mac("00:00:00:00:00:00") == ""
    assert validador_mac.es_mac_valida("AA:BB:CC:DD:EE:FF") is True
    assert validador_mac.es_mac_valida("invalida") is False

    monkeypatch.setattr(
        validador_mac,
        "obtener_todas_las_macs",
        lambda: [{"interfaz": "Wi-Fi", "mac": "F8:5E:A0:64:0F:46"}],
    )
    assert validador_mac.estacion_autorizada(["f8-5e-a0-64-0f-46"]) is True
    assert validador_mac.estacion_autorizada(["11:22:33:44:55:66"]) is False


def test_monitor_usb_detecta_nueva_unidad_extraible(monkeypatch) -> None:
    estado = [types.SimpleNamespace(device="C:\\", opts="rw,fixed")]
    monkeypatch.setattr(monitor_usb.psutil, "disk_partitions", lambda all=False: estado)

    mon = monitor_usb.MonitorUSB()
    assert mon.detectar_nuevas_unidades() == []

    estado.append(types.SimpleNamespace(device="E:\\", opts="rw,removable"))
    assert mon.detectar_nuevas_unidades() == ["E:\\"]
    assert mon.detectar_nuevas_unidades() == []


def test_monitor_procesos_no_duplica_multiples_instancias(monkeypatch) -> None:
    procesos = [
        types.SimpleNamespace(info={"name": "parsecd.exe"}),
        types.SimpleNamespace(info={"name": "parsecd.exe"}),
        types.SimpleNamespace(info={"name": "AnyDesk.exe"}),
    ]
    monkeypatch.setattr(monitor_procesos.psutil, "process_iter", lambda attrs: procesos)

    mon = monitor_procesos.MonitorProcesosRemotos()
    alertas = mon.detectar_procesos_prohibidos()
    assert alertas == [
        ("ACCESO_REMOTO_PARSEC", "parsecd.exe"),
        ("ACCESO_REMOTO_ANYDESK", "anydesk.exe"),
    ]
    # En la siguiente pasada siguen activos, no deben volver a disparar
    assert mon.detectar_procesos_prohibidos() == []
