"""Pruebas unitarias para normalizador_ios.py (comandos Redes I y EditorLineaCLI)."""

import pytest

from capture.normalizador_ios import EditorLineaCLI, normalizar_comando_ios


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("en", "enable"),
        ("conf t", "configure terminal"),
        ("hos R1", "hostname R1"),
        ("ban m Acceso restringido", "banner motd Acceso restringido"),
        ("en pass cisco", "enable password cisco"),
        ("en sec 1234", "enable secret 1234"),
        ("line con 0", "line console 0"),
        ("pass cisco", "password cisco"),
        ("serv pass", "service password-encryption"),
        ("cop r s", "copy running-config startup-config"),
        ("wr", "write memory"),
        ("do wr", "do write memory"),
        ("ex", "exit"),
        ("int r g0/1-2", "interface range g0/1-2"),
        ("int ran f0/1-4", "interface range f0/1-4"),
        ("int po 1", "interface port-channel 1"),
        ("int s0/1/0", "interface s0/1/0"),
        ("int g0/0.2", "interface g0/0.2"),
        ("ip add 10.0.0.1 255.255.255.252", "ip address 10.0.0.1 255.255.255.252"),
        ("no sh", "no shutdown"),
        ("sh", "shutdown"),
        ("ip dhcp exc 192.168.1.1 192.168.1.10", "ip dhcp excluded-address 192.168.1.1 192.168.1.10"),
        ("def 192.168.1.1", "default-router 192.168.1.1"),
        ("dns 8.8.8.8", "dns-server 8.8.8.8"),
        ("ip ro 10.0.0.0 255.0.0.0 192.168.1.2", "ip route 10.0.0.0 255.0.0.0 192.168.1.2"),
        ("rou rip", "router rip"),
        ("ver 2", "version 2"),
        ("no au", "no auto-summary"),
        ("net 192.168.0.0", "network 192.168.0.0"),
        ("encap dot1q 10", "encapsulation dot1q 10"),
        ("sw mo tr", "switchport mode trunk"),
        ("sw mo acc", "switchport mode access"),
        ("sw acc vlan 20", "switchport access vlan 20"),
        ("no sw mo tr", "no switchport mode trunk"),
        ("vtp mo ser", "vtp mode server"),
        ("vtp mo cli", "vtp mode client"),
        ("vtp mo trans", "vtp mode transparent"),
        ("vtp dom ucb", "vtp domain ucb"),
        ("vtp pass redes1", "vtp password redes1"),
        ("ch 1 mo des", "channel-group 1 mode desirable"),
        ("ch 1 mo act", "channel-group 1 mode active"),
        ("ch 1 mo au", "channel-group 1 mode auto"),
        ("ch 1 mo pas", "channel-group 1 mode passive"),
        ("sh run", "show running-config"),
        ("sh ip int br", "show ip interface brief"),
        ("sh vl br", "show vlan brief"),
    ],
)
def test_normalizar_comandos_redes_i(entrada: str, esperado: str) -> None:
    assert normalizar_comando_ios(entrada) == esperado


def test_normalizar_comando_desconocido_se_mantiene() -> None:
    assert normalizar_comando_ios("ocnf t") == "ocnf t"
    assert normalizar_comando_ios("") == ""


def test_editor_historial_flechas_y_cursor() -> None:
    editor = EditorLineaCLI()
    for tecla in list("net 192.168.0.0 0.0.0.255") + ["[enter]"]:
        res = editor.procesar_tecla(tecla)
    assert res == ("teclado", "net 192.168.0.0 0.0.0.255")

    secuencia_edicion = ["[up]"] + ["[left]"] * 12 + ["[backspace]", "1", "[enter]"]
    resultado = None
    for tecla in secuencia_edicion:
        resultado = editor.procesar_tecla(tecla)
    assert resultado == ("historial_flechas", "net 192.168.1.0 0.0.0.255")


def test_editor_ayuda_ios_conserva_buffer_y_tab_espacia() -> None:
    editor = EditorLineaCLI()
    for tecla in ["i", "p", "[tab]"]:
        assert editor.procesar_tecla(tecla) is None

    ayuda = editor.procesar_tecla("?")
    assert ayuda == ("ayuda_ios", "ip ?")

    for tecla in list("add 10.0.0.1 255.255.255.0"):
        editor.procesar_tecla(tecla)
    assert editor.procesar_tecla("[enter]") == ("teclado", "ip add 10.0.0.1 255.255.255.0")


def test_editor_home_end_delete_y_down() -> None:
    editor = EditorLineaCLI()
    for tecla in list("xenable") + ["[home]", "[delete]", "[end]"]:
        editor.procesar_tecla(tecla)
    assert editor.procesar_tecla("[enter]") == ("teclado", "enable")

    editor.procesar_tecla("[up]")
    editor.procesar_tecla("[down]")
    assert editor.procesar_tecla("[enter]") is None
