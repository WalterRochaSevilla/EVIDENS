"""Pruebas unitarias para módulos de control (hosts, MAC, USB y procesos remotos)."""

import types
from pathlib import Path

from capture import buffer_video
from control import administrador_hosts, gestor_pkt, monitor_procesos, monitor_usb, validador_mac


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


def test_gestor_pkt_aborta_ctrl_s_si_foco_no_es_packet_tracer(monkeypatch) -> None:
    pausas: list[float] = []
    acciones_teclado: list[str] = []
    intentos_foco = {"n": 0}

    class _FakeUser32:
        def ShowWindow(self, _h: int, _cmd: int) -> int:
            return 1

        def BringWindowToTop(self, _h: int) -> int:
            return 1

        def SetForegroundWindow(self, _h: int) -> int:
            intentos_foco["n"] += 1
            return 0

        def GetForegroundWindow(self) -> int:
            return 999

        def PostMessageW(self, *_args: object) -> int:
            return 1

    monkeypatch.setattr(gestor_pkt, "_user32", _FakeUser32())
    monkeypatch.setattr(gestor_pkt, "_buscar_ventanas_packet_tracer", lambda: [(123, "Cisco Packet Tracer")])
    monkeypatch.setattr(gestor_pkt, "_obtener_proceso_hwnd", lambda _h: "brave.exe")
    monkeypatch.setattr(gestor_pkt.time, "sleep", lambda s: pausas.append(s))
    monkeypatch.setattr(gestor_pkt, "_enviar_ctrl_s", lambda: acciones_teclado.append("CTRL+S"))
    monkeypatch.setattr(gestor_pkt, "_enviar_enter", lambda: acciones_teclado.append("ENTER"))

    assert gestor_pkt.guardar_y_cerrar_packet_tracer() is False
    assert intentos_foco["n"] == 5
    assert pausas == [0.25, 0.25, 0.25, 0.25, 0.25]
    assert acciones_teclado == []


def test_gestor_pkt_envia_ctrl_s_solo_con_foco_en_packet_tracer(monkeypatch) -> None:
    acciones_teclado: list[str] = []
    foco_llamadas = {"n": 0}

    class _FakeUser32:
        def ShowWindow(self, _h: int, _cmd: int) -> int:
            return 1

        def BringWindowToTop(self, _h: int) -> int:
            return 1

        def SetForegroundWindow(self, _h: int) -> int:
            return 1

        def GetForegroundWindow(self) -> int:
            foco_llamadas["n"] += 1
            return 123 if foco_llamadas["n"] in (2, 3) else 999

        def PostMessageW(self, *_args: object) -> int:
            return 1

    monkeypatch.setattr(gestor_pkt, "_user32", _FakeUser32())
    monkeypatch.setattr(gestor_pkt, "_buscar_ventanas_packet_tracer", lambda: [(123, "Cisco Packet Tracer")])
    monkeypatch.setattr(
        gestor_pkt, "_obtener_proceso_hwnd", lambda h: "packettracer.exe" if h == 123 else "brave.exe"
    )
    monkeypatch.setattr(gestor_pkt.time, "sleep", lambda _s: None)
    monkeypatch.setattr(gestor_pkt, "_hay_packet_tracer_activo", lambda: True)
    monkeypatch.setattr(gestor_pkt, "_enviar_ctrl_s", lambda: acciones_teclado.append("CTRL+S"))
    monkeypatch.setattr(gestor_pkt, "_enviar_enter", lambda: acciones_teclado.append("ENTER"))

    assert gestor_pkt.guardar_y_cerrar_packet_tracer() is True
    # Solo se envió Ctrl+S cuando tenía foco en Packet Tracer; Enter se omitió al perder foco
    assert acciones_teclado == ["CTRL+S"]


def test_gestor_pkt_selecciona_ventana_principal_y_transfiere_foco_con_attach(monkeypatch) -> None:
    ventanas = [(10, "Router0"), (20, "Switch1"), (30, "Cisco Packet Tracer - Rocha.pkt")]
    principal = gestor_pkt.localizar_ventana_principal_pt(ventanas)
    assert principal == (30, "Cisco Packet Tracer - Rocha.pkt")
    assert gestor_pkt.localizar_ventana_principal_pt([(10, "Router0")]) is None

    attach_calls: list[tuple[int, int, bool]] = []
    fg_actual = {"hwnd": 999}

    class _FakeUser32Attach:
        def GetForegroundWindow(self) -> int:
            return fg_actual["hwnd"]

        def GetWindowThreadProcessId(self, hwnd: int, _pid: object) -> int:
            return 200 if hwnd == 30 else 300

        def AttachThreadInput(self, tid1: int, tid2: int, attach: bool) -> int:
            attach_calls.append((tid1, tid2, bool(attach)))
            return 1

        def ShowWindow(self, _h: int, _cmd: int) -> int:
            return 1

        def BringWindowToTop(self, _h: int) -> int:
            return 1

        def SetForegroundWindow(self, hwnd: int) -> int:
            fg_actual["hwnd"] = hwnd
            return 1

    monkeypatch.setattr(gestor_pkt, "_user32", _FakeUser32Attach())
    monkeypatch.setattr(gestor_pkt, "_kernel32", types.SimpleNamespace(GetCurrentThreadId=lambda: 100))
    monkeypatch.setattr(gestor_pkt, "_obtener_proceso_hwnd", lambda h: "packettracer.exe" if h == 30 else "brave.exe")
    monkeypatch.setattr(gestor_pkt.time, "sleep", lambda _s: None)

    assert gestor_pkt._enfocar_packet_tracer(30) is True
    assert any(c[2] is True for c in attach_calls)
    assert any(c[2] is False for c in attach_calls)


def test_hosts_nunca_bloquea_dominios_cisco_y_compatibilidad_pkt(tmp_path: Path, monkeypatch) -> None:
    hosts_falso = tmp_path / "hosts"
    hosts_falso.write_text("127.0.0.1 localhost\r\n", encoding="utf-8")
    monkeypatch.setattr(administrador_hosts, "HOSTS_FILE_PATH", hosts_falso)
    monkeypatch.setattr(administrador_hosts, "es_administrador", lambda: True)
    monkeypatch.setattr(administrador_hosts, "vaciar_cache_dns", lambda: None)

    assert administrador_hosts.aplicar_bloqueo(
        ["chatgpt.com", "netacad.com", "skillsforall.com", "id.cisco.com", "cisco.com"]
    ) is True
    contenido = hosts_falso.read_text(encoding="utf-8")
    assert "chatgpt.com" in contenido
    assert "netacad.com" not in contenido
    assert "skillsforall.com" not in contenido
    assert "cisco.com" not in contenido

    monkeypatch.setattr(gestor_pkt, "obtener_version_packet_tracer", lambda: "8.2.2.0400")
    monkeypatch.setattr(
        gestor_pkt,
        "_buscar_ventanas_packet_tracer",
        lambda: [(10, "Cisco Packet Tracer"), (11, "Incompatible Version")],
    )
    aviso = gestor_pkt.inspeccionar_compatibilidad_packet_tracer(tmp_path / "Rocha.pkt")
    assert aviso is not None
    assert aviso["motivo"] == "PT_VERSION_INCOMPATIBLE"
    assert "8.2.2.0400" in aviso["detalle"]


def test_buffer_video_multimonitor_y_dimensiones_pares() -> None:
    w1, h1 = buffer_video.calcular_dimensiones_pares(1920, 1080)
    w2, h2 = buffer_video.calcular_dimensiones_pares(3840, 1080)
    w3, h3 = buffer_video.calcular_dimensiones_pares(1366, 768)
    for w, h in ((w1, h1), (w2, h2), (w3, h3)):
        assert w >= 2 and h >= 2 and w % 2 == 0 and h % 2 == 0
    assert w2 > w1  # Doble monitor horizontal aprovecha ancho mayor proporcionalmente
