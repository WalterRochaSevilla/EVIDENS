"""Normalización de comandos Cisco IOS (Redes I) sin regex complejos y editor CLI (↑/↓/←/→ y ?)."""

_REGLAS_PREFIJO_IOS: tuple[tuple[tuple[tuple[str, int], ...], bool, str], ...] = (
    # Básicos y seguridad
    ((("enable", 2), ("password", 4)), True, "enable password"),
    ((("enable", 2), ("secret", 3)), True, "enable secret"),
    ((("enable", 2),), False, "enable"),
    ((("configure", 4), ("terminal", 1)), False, "configure terminal"),
    ((("hostname", 3),), True, "hostname"),
    ((("banner", 3), ("motd", 1)), True, "banner motd"),
    ((("line", 3), ("console", 3)), True, "line console"),
    ((("password", 4),), True, "password"),
    ((("service", 4), ("password-encryption", 4)), False, "service password-encryption"),
    ((("copy", 3), ("running-config", 1), ("startup-config", 1)), False, "copy running-config startup-config"),
    ((("write", 2),), False, "write memory"),
    ((("do", 2), ("write", 2)), False, "do write memory"),
    ((("exit", 2),), False, "exit"),
    # Interfaces, subinterfaces, EtherChannel e IP
    ((("interface", 3), ("range", 1)), True, "interface range"),
    ((("interface", 3), ("port-channel", 2)), True, "interface port-channel"),
    ((("interface", 3),), True, "interface"),
    ((("ip", 2), ("address", 2)), True, "ip address"),
    ((("shutdown", 2),), False, "shutdown"),
    # DHCP
    ((("ip", 2), ("dhcp", 4), ("excluded-address", 3)), True, "ip dhcp excluded-address"),
    ((("default-router", 3),), True, "default-router"),
    ((("dns-server", 3),), True, "dns-server"),
    # Enrutamiento estático y dinámico (RIP v2)
    ((("ip", 2), ("route", 2)), True, "ip route"),
    ((("router", 3), ("rip", 3)), False, "router rip"),
    ((("version", 3),), True, "version"),
    ((("auto-summary", 2),), False, "auto-summary"),
    ((("network", 3),), True, "network"),
    # VLANs, Switchport, VTP y EtherChannel
    ((("encapsulation", 3), ("dot1q", 5)), True, "encapsulation dot1q"),
    ((("switchport", 2), ("mode", 2), ("trunk", 2)), False, "switchport mode trunk"),
    ((("switchport", 2), ("mode", 2), ("access", 3)), False, "switchport mode access"),
    ((("switchport", 2), ("access", 3), ("vlan", 4)), True, "switchport access vlan"),
    ((("vtp", 3), ("mode", 2), ("server", 3)), False, "vtp mode server"),
    ((("vtp", 3), ("mode", 2), ("client", 3)), False, "vtp mode client"),
    ((("vtp", 3), ("mode", 2), ("transparent", 5)), False, "vtp mode transparent"),
    ((("vtp", 3), ("domain", 3)), True, "vtp domain"),
    ((("vtp", 3), ("password", 4)), True, "vtp password"),
    # Consultas show
    ((("show", 2), ("running-config", 3)), False, "show running-config"),
    ((("show", 2), ("ip", 2), ("interface", 3), ("brief", 2)), False, "show ip interface brief"),
    ((("show", 2), ("vlan", 2), ("brief", 2)), False, "show vlan brief"),
    ((("show", 2), ("vlan", 2)), False, "show vlan brief"),
)

_MODOS_ETHERCHANNEL: dict[str, str] = {
    "des": "desirable", "desirable": "desirable",
    "act": "active", "active": "active",
    "au": "auto", "auto": "auto",
    "pas": "passive", "passive": "passive",
    "on": "on",
}


def _es_prefijo(token: str, palabra: str, min_len: int) -> bool:
    t = token.lower()
    return len(t) >= min_len and palabra.startswith(t)


def _normalizar_channel_group(tokens: list[str]) -> str | None:
    if len(tokens) != 4 or not _es_prefijo(tokens[0], "channel-group", 2):
        return None
    if not tokens[1].isdigit() or not _es_prefijo(tokens[2], "mode", 2):
        return None
    modo = _MODOS_ETHERCHANNEL.get(tokens[3].lower())
    return f"channel-group {tokens[1]} mode {modo}" if modo else None


def _coincide_regla(tokens: list[str], prefijos: tuple[tuple[str, int], ...], tiene_args: bool) -> bool:
    n = len(prefijos)
    if (tiene_args and len(tokens) <= n) or (not tiene_args and len(tokens) != n):
        return False
    return all(_es_prefijo(tokens[i], pal, min_l) for i, (pal, min_l) in enumerate(prefijos))


def _normalizar_base(texto: str) -> str:
    tokens = texto.split()
    if not tokens:
        return ""
    ch = _normalizar_channel_group(tokens)
    if ch:
        return ch
    for prefijos, tiene_args, expansion in _REGLAS_PREFIJO_IOS:
        if _coincide_regla(tokens, prefijos, tiene_args):
            args = " ".join(tokens[len(prefijos):])
            return f"{expansion} {args}".strip()
    return " ".join(tokens)


def normalizar_comando_ios(comando: str) -> str:
    """Expande abreviaturas Cisco IOS (incluyendo comandos negados con prefijo 'no ')."""
    texto = " ".join((comando or "").split())
    if texto.lower().startswith("no "):
        return f"no {_normalizar_base(texto[3:].strip())}"
    return _normalizar_base(texto)


class EditorLineaCLI:
    """Simula el búfer de edición y el historial de flechas ↑/↓ de una consola Cisco IOS."""

    def __init__(self) -> None:
        self.chars: list[str] = []
        self.cursor: int = 0
        self.historial: list[str] = []
        self.idx_hist: int | None = None
        self.desde_historial: bool = False
        self._acciones = {
            "[backspace]": self._borrar_anterior,
            "[delete]": self._borrar_actual,
            "[left]": self._mover_izquierda,
            "[right]": self._mover_derecha,
            "[home]": self._ir_inicio,
            "[end]": self._ir_fin,
            "[up]": self._subir_historial,
            "[down]": self._bajar_historial,
            "[space]": self._insertar_espacio,
            "[tab]": self._insertar_tab,
        }

    def _cargar_historial(self, indice: int) -> None:
        self.idx_hist = indice
        self.chars = list(self.historial[indice])
        self.cursor, self.desde_historial = len(self.chars), True

    def _reiniciar_linea(self) -> None:
        self.chars, self.cursor, self.idx_hist, self.desde_historial = [], 0, None, False

    def _borrar_anterior(self) -> None:
        if self.cursor > 0:
            self.chars.pop(self.cursor - 1)
            self.cursor -= 1

    def _borrar_actual(self) -> None:
        if self.cursor < len(self.chars):
            self.chars.pop(self.cursor)

    def _mover_izquierda(self) -> None:
        self.cursor = max(0, self.cursor - 1)

    def _mover_derecha(self) -> None:
        self.cursor = min(len(self.chars), self.cursor + 1)

    def _ir_inicio(self) -> None:
        self.cursor = 0

    def _ir_fin(self) -> None:
        self.cursor = len(self.chars)

    def _subir_historial(self) -> None:
        if not self.historial:
            return
        idx = len(self.historial) - 1 if self.idx_hist is None else max(0, self.idx_hist - 1)
        self._cargar_historial(idx)

    def _bajar_historial(self) -> None:
        if self.idx_hist is None:
            return
        if self.idx_hist + 1 < len(self.historial):
            self._cargar_historial(self.idx_hist + 1)
        else:
            self._reiniciar_linea()

    def _insertar_espacio(self) -> None:
        self.chars.insert(self.cursor, " ")
        self.cursor += 1

    def _insertar_tab(self) -> None:
        if self.cursor > 0 and self.chars[self.cursor - 1] != " ":
            self._insertar_espacio()

    def procesar_tecla(self, tecla: str) -> tuple[str, str] | None:
        if tecla == "[enter]":
            texto = "".join(self.chars).strip()
            origen = "historial_flechas" if self.desde_historial else "teclado"
            if texto:
                self.historial.append(texto)
            self._reiniciar_linea()
            return (origen, texto) if texto else None
        if tecla == "?":
            return ("ayuda_ios", f"{''.join(self.chars).strip()} ?".strip())
        accion = self._acciones.get(tecla)
        if accion:
            accion()
        elif tecla and not tecla.startswith("["):
            self.chars.insert(self.cursor, tecla)
            self.cursor += 1
        return None
