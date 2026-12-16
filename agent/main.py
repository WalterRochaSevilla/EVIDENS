"""Punto de entrada principal del cliente portable EVIDENS con recuperación, alertas y subida."""

import atexit, faulthandler, os, sys, time
from pathlib import Path
from tkinter import messagebox
from typing import Any

directorio_actual = Path(__file__).resolve().parent
if str(directorio_actual) not in sys.path:
    sys.path.insert(0, str(directorio_actual))

from capture.buffer_video import BufferCircularVideo
from capture.recolector_teclado import RecolectorTeclado, evaluar_alerta_entorno_con_detalle, obtener_hwnd_activo, obtener_proceso_de_ventana, obtener_titulo_ventana
from control.administrador_hosts import aplicar_bloqueo, es_administrador, hosts_estan_bloqueados, relanzar_como_administrador, restaurar_hosts
from control.gestor_pkt import guardar_y_cerrar_packet_tracer_con_estado, inspeccionar_compatibilidad_packet_tracer, packet_tracer_esta_abierto
from control.monitor_procesos import MonitorProcesosRemotos
from control.monitor_usb import MonitorUSB
from control.validador_mac import obtener_mac_principal
from core.cliente_api import consultar_orden_asincrona, descargar_archivo_sesion, enviar_alerta_asincrona, resolver_servidor_inicial_asincrono, subir_evidencia_multipart, validar_token_asincrono
from core.cliente_ws import ClienteWebSocketEstacion
from core.configuracion import BUFFER_VIDEO_SECONDS, CHECKPOINT_INTERVAL_SEC, INACTIVITY_ALERT_SECONDS, SERVER_POLL_INTERVAL_SEC, obtener_directorio_base_evidencias
from core.instrucciones import preparar_archivo_instrucciones
from core.recuperacion import anexar_eventos_jsonl, calcular_rutas_estudiante, cargar_sesion_interrumpida, consolidar_y_empaquetar_entrega, guardar_checkpoint_estado, limpiar_marca_sesion_activa, limpiar_nombre_carpeta, listar_archivos_pkt, preparar_carpetas_estudiante
from ui.ventanas_tk import InterfazFases

_VENTANAS_PROPIAS_IGNORAR = ("evidens - cliente", "autorización docente", "panel de control docente")


class OrquestadorAgente:
    """Coordina la interfaz, alertas en vivo, inactividad, búfer de video, USB y subida."""

    def __init__(self) -> None:
        self.mac_estacion = obtener_mac_principal()
        self.app = InterfazFases(mac_estacion=self.mac_estacion)
        self.recolector, self.buffer_video = RecolectorTeclado(), BufferCircularVideo(max_cuadros=BUFFER_VIDEO_SECONDS)
        self.monitor_usb, self.monitor_remotos = MonitorUSB(), MonitorProcesosRemotos()
        self.nombre_estudiante, self.nombre_sesion, self.token_actual, self.session_id = "", "", "", 0
        self.tiene_topologia_custom, self.tiene_instrucciones_srv = False, False
        self.nombre_instrucciones_srv, self.motivo_anulacion = "", ""
        self.dominios_bloqueo: list[str] | None = None
        self.palabras_extra: tuple[str, ...] = ()
        self.carpeta_estudiante, self.carpeta_trabajo, self.ruta_pkt_asignado, self.ruta_instrucciones = Path("."), Path("."), None, None
        self.alertas_ventana: list[dict[str, Any]] = []
        self.historial_ventanas: list[dict[str, Any]] = []
        self.cierres_forzados: list[str] = []
        self.cliente_ws: ClienteWebSocketEstacion | None = None
        self._ultima_alerta_key, self._ticks_transcurridos, self._sondeo_activo = "", 0, False
        self._ultimo_actividad_ts, self._inactividad_notificada, self._pt_visto_abierto = time.time(), False, False
        self.app.configurar_salida_forzada(self._salir); self.app.protocol("WM_DELETE_WINDOW", self._al_intentar_cerrar_ventana)

    def iniciar(self) -> None:
        sesion_previa = cargar_sesion_interrumpida()
        if sesion_previa:
            self._recuperar_sesion_interrumpida(sesion_previa)
        else:
            if hosts_estan_bloqueados() and es_administrador(): restaurar_hosts()
            self.app.mostrar_fase_conexion()
            resolver_servidor_inicial_asincrono(self._al_resolver_servidor_inicial)
        self.app.mainloop()

    def _al_resolver_servidor_inicial(self, _url: str, disponible: bool) -> None:
        self.app.after(
            0,
            lambda: self.app.mostrar_fase_token(
                al_validar=self._procesar_registro_inicial,
                pedir_fallback_lan=not disponible,
            ),
        )

    def _registrar_alerta(
        self, motivo: str, ventana: str, proceso: str, volcar: bool = True, detalle: str = ""
    ) -> None:
        clip = self.buffer_video.volcar_clip(self.carpeta_estudiante / "clips", motivo) if volcar else None
        alerta: dict[str, Any] = {
            "timestamp": round(time.time(), 2), "hora": time.strftime("%H:%M:%S"),
            "termino_detectado": motivo, "ventana": ventana, "proceso": proceso,
            "clip_evidencia": clip or "sin_clip",
        }
        if detalle:
            alerta["detalle"] = detalle[:300]
        self.alertas_ventana.append(alerta)
        if not (self.cliente_ws and self.cliente_ws.enviar_alerta(alerta)):
            enviar_alerta_asincrona(self.token_actual, alerta)

    def _registrar_ventana_activa(self, titulo: str, proceso: str) -> None:
        if not titulo and not proceso: return
        t_min, p_min = (titulo or "").lower(), (proceso or "").lower()
        if "evidens_cliente" in p_min or any(k in t_min for k in _VENTANAS_PROPIAS_IGNORAR): return
        titulo_limpio = "Packet Tracer (Topología)" if t_min.startswith("cisco packet tracer") else (titulo or "(Sin título)")
        if self.historial_ventanas and self.historial_ventanas[-1]["ventana"] == titulo_limpio and self.historial_ventanas[-1]["proceso"] == proceso:
            self.historial_ventanas[-1]["duracion_seg"] += 1
        else:
            self.historial_ventanas.append({"timestamp": round(time.time(), 2), "hora": time.strftime("%H:%M:%S"), "ventana": titulo_limpio, "proceso": proceso or "desconocido", "duracion_seg": 1})

    def _recuperar_sesion_interrumpida(self, sesion: dict[str, Any]) -> None:
        self.nombre_estudiante, self.nombre_sesion, self.token_actual = str(sesion.get("estudiante", "Estudiante")), str(sesion.get("sesion", "")), str(sesion.get("token", "REC"))
        self.carpeta_estudiante, self.carpeta_trabajo, self.ruta_pkt_asignado = preparar_carpetas_estudiante(self.nombre_estudiante, self.nombre_sesion)
        self.alertas_ventana, self.historial_ventanas = list(sesion.get("alertas_ventana", [])), list(sesion.get("historial_ventanas", []))
        self.buffer_video.clips_generados, self.cierres_forzados = list(sesion.get("clips", [])), list(sesion.get("cierres_forzados", []))
        self.cierres_forzados.append(f"Recuperación tras cierre abrupto ({time.strftime('%H:%M:%S')})")
        self._iniciar_websocket_estacion()
        self._registrar_alerta("CIERRE_FORZADO_O_APAGON", "Sistema", "recuperacion", volcar=False)
        self._arrancar_examen_con_hora_fin(float(sesion.get("hora_fin", time.time() + 1800)), es_recuperacion=True)

    def _procesar_registro_inicial(self, nombre: str, token: str) -> None:
        def _al_validar(datos: dict[str, Any] | None, error: str) -> None:
            self.app.after(0, lambda: self._aplicar_resultado_validacion(nombre, token, datos, error))
        validar_token_asincrono(nombre, token, self.mac_estacion, _al_validar)

    def _aplicar_resultado_validacion(self, nombre: str, token: str, datos: dict[str, Any] | None, error: str) -> None:
        if error or not datos:
            self.app.restaurar_boton_validacion()
            messagebox.showerror("Token no válido", error or "No existe una sesión de examen activa."); return
        self.nombre_estudiante, self.nombre_sesion, self.token_actual = str(datos.get("student_name", nombre)), str(datos.get("session_name", "")), str(datos.get("station_token", token))
        self.session_id = int(datos.get("session_id", 0))
        self.tiene_topologia_custom = bool(datos.get("has_topology_file", False))
        self.tiene_instrucciones_srv = bool(datos.get("has_instructions_file", False))
        self.nombre_instrucciones_srv = str(datos.get("instructions_file_name") or "").strip()
        doms = datos.get("blocked_domains")
        self.dominios_bloqueo = [str(d) for d in doms] if isinstance(doms, list) and doms else None
        self.palabras_extra = tuple(str(k) for k in datos.get("monitored_keywords", []) if str(k).strip())
        restantes = int(datos.get("remaining_seconds", int(datos.get("duration_minutes", 90)) * 60))
        self.carpeta_estudiante, self.carpeta_trabajo = calcular_rutas_estudiante(self.nombre_estudiante, self.nombre_sesion)
        detalles = f"Sesión     : {self.nombre_sesion}\nEstudiante : {self.nombre_estudiante}  |  Grupo: {datos.get('vlsm_group', '')}\nMAC Equipo : {self.mac_estacion}\n\n{datos.get('vlsm_content', '')}"
        self._iniciar_websocket_estacion()
        if datos.get("enabled"):
            self._arrancar_examen_con_hora_fin(time.time() + restantes); return
        self.app.mostrar_fase_vlsm({"detalles": detalles}, lambda: self._arrancar_examen_con_hora_fin(time.time() + restantes))
        self.app.after(2500, self._sondear_habilitacion_vlsm)

    def _iniciar_websocket_estacion(self) -> None:
        if self.cliente_ws is not None:
            self.cliente_ws.detener()
        self.cliente_ws = ClienteWebSocketEstacion(
            self.token_actual,
            lambda orden: self.app.after(0, lambda: self._aplicar_orden_remota(orden)),
        )
        self.cliente_ws.iniciar()

    def _aplicar_orden_remota(self, orden: dict[str, Any] | None) -> None:
        if not orden: return
        estado = str(orden.get("accion", "")).upper()
        if estado in ("FINALIZADO_POR_DOCENTE", "ANULADO_POR_DOCENTE"):
            self.motivo_anulacion = str(orden.get("motivo_anulacion", "")).strip()
            if self.app.examen_activo:
                self.app.disparar_finalizacion(estado)
            elif self.app.en_espera_vlsm:
                self._finalizar_examen(estado)
            return
        if self.app.en_espera_vlsm and orden.get("habilitado"):
            restantes = int(orden.get("remaining_seconds", orden.get("duracion_segundos", 5400)))
            self._arrancar_examen_con_hora_fin(time.time() + restantes); return
        if not self.app.examen_activo: return
        if "remaining_seconds" in orden:
            nueva_fin = time.time() + max(0, int(orden["remaining_seconds"]))
            if abs(nueva_fin - self.app.hora_fin) > 4: self.app.sincronizar_hora_fin(nueva_fin)
        elif orden.get("delta_segundos"):
            self.app.ajustar_tiempo(int(orden["delta_segundos"]))

    def _lanzar_consulta_asincrona(self, callback: Any) -> None:
        if self._sondeo_activo: return
        self._sondeo_activo = True
        def _entregar(orden: dict[str, Any] | None) -> None:
            self._sondeo_activo = False
            try: self.app.after(0, lambda: callback(orden))
            except Exception: pass
        consultar_orden_asincrona(self.token_actual, self.mac_estacion, _entregar)

    def _sondear_habilitacion_vlsm(self) -> None:
        if not self.app.en_espera_vlsm: return
        if self.cliente_ws and self.cliente_ws.esta_conectado:
            self.app.after(4000, self._sondear_habilitacion_vlsm); return
        def _al_responder(orden: dict[str, Any] | None) -> None:
            if not self.app.en_espera_vlsm: return
            if orden and orden.get("habilitado"):
                self._aplicar_orden_remota(orden); return
            self.app.after(2500, self._sondear_habilitacion_vlsm)
        self._lanzar_consulta_asincrona(_al_responder)

    def _descargar_recursos_sesion(self) -> None:
        if self.session_id <= 0: return
        if self.tiene_topologia_custom:
            nombre_pkt = f"{limpiar_nombre_carpeta(self.nombre_estudiante)}.pkt"
            pkt_srv = descargar_archivo_sesion(self.session_id, "topology", self.carpeta_trabajo, nombre_forzado=nombre_pkt)
            if pkt_srv and pkt_srv.exists(): self.ruta_pkt_asignado = pkt_srv
        if self.tiene_instrucciones_srv:
            inst_srv = descargar_archivo_sesion(
                self.session_id,
                "instructions",
                self.carpeta_estudiante,
                nombre_forzado=self.nombre_instrucciones_srv or None,
            )
            if inst_srv and inst_srv.exists():
                self.ruta_instrucciones = preparar_archivo_instrucciones(inst_srv, self.carpeta_estudiante)

    def _verificar_compatibilidad_pt_inicial(self) -> None:
        if not self.app.examen_activo:
            return
        aviso = inspeccionar_compatibilidad_packet_tracer(self.ruta_pkt_asignado)
        if aviso:
            self._registrar_alerta(
                aviso["motivo"], aviso["ventana"], "packettracer.exe",
                volcar=True, detalle=aviso["detalle"],
            )

    def _arrancar_examen_con_hora_fin(self, hora_fin: float, es_recuperacion: bool = False) -> None:
        self.carpeta_estudiante, self.carpeta_trabajo, self.ruta_pkt_asignado = preparar_carpetas_estudiante(self.nombre_estudiante, self.nombre_sesion)
        if not es_recuperacion: self._descargar_recursos_sesion()
        self.monitor_usb.reiniciar_base(); self.monitor_remotos.reiniciar()
        self._ultimo_actividad_ts, self._inactividad_notificada, self._pt_visto_abierto = time.time(), False, False
        if not aplicar_bloqueo(self.dominios_bloqueo): self._registrar_alerta("BLOQUEO_NO_APLICADO", "hosts", "sistema", volcar=False)
        if not es_recuperacion:
            for ruta_auto in (self.ruta_pkt_asignado, self.ruta_instrucciones):
                if ruta_auto and ruta_auto.exists():
                    try: os.startfile(str(ruta_auto))
                    except OSError: pass
            self.app.after(4500, self._verificar_compatibilidad_pt_inicial)
        self.recolector.iniciar()
        aviso = "⚠ SESIÓN RECUPERADA TRAS CIERRE INESPERADO.\n\n" if es_recuperacion else ""
        instrucciones = f"{aviso}1. Trabaje directamente en el archivo .pkt abierto por EVIDENS (guarde con Ctrl+S).\n2. Al concluir el tiempo, EVIDENS guardará, cerrará Packet Tracer y enviará su entrega.\n3. No abra Bloc de notas, navegadores ni conecte memorias USB."
        self.app.mostrar_fase_examen(hora_fin, instrucciones, self._finalizar_examen, ruta_instrucciones=self.ruta_instrucciones)
        self._guardar_checkpoint("EN_CURSO"); self._ciclo_supervision_principal()

    def _ciclo_supervision_principal(self) -> None:
        if not self.app.examen_activo: return
        self.app.avanzar_un_segundo()
        if not self.app.examen_activo: return
        self.buffer_video.capturar_cuadro(); self._resolver_portapapeles_seguro()
        alerta_txt = self._inspeccionar_entorno_y_usb(); self._ticks_transcurridos += 1
        if self._ticks_transcurridos % CHECKPOINT_INTERVAL_SEC == 0: self._guardar_checkpoint("EN_CURSO")
        if self._ticks_transcurridos % SERVER_POLL_INTERVAL_SEC == 0: self._procesar_ordenes_remotas()
        self.app.actualizar_estado_supervision(len(self.alertas_ventana), len(self.buffer_video.clips_generados), alerta_txt)
        self.app.after(1000, self._ciclo_supervision_principal)

    def _resolver_portapapeles_seguro(self) -> None:
        if not self.recolector.hay_portapapeles_pendiente(): return
        try: texto = str(self.app.clipboard_get())[:400]
        except Exception: texto = ""
        for alerta in self.recolector.resolver_portapapeles_en_hilo_principal(texto):
            frag = alerta.get("fragmento", "")
            detalle = f"Origen externo {alerta['proceso_origen']} ({alerta['ventana_origen']}): «{frag}»" if frag else f"Origen externo: {alerta['proceso_origen']}"
            self._registrar_alerta("PEGADO_DESDE_ORIGEN_EXTERNO", f"{alerta['ventana_origen']} -> {alerta['ventana_destino']}", alerta["proceso_origen"], detalle=detalle)

    def _inspeccionar_entorno_y_usb(self) -> str:
        ultima = ""
        for unidad in self.monitor_usb.detectar_nuevas_unidades():
            self._registrar_alerta("USB_CONECTADO", f"Unidad {unidad}", "explorador", detalle=f"Unidad extraíble detectada: {unidad}"); ultima = f"USB_CONECTADO ({unidad})"
        for alerta_ram in self.recolector.extraer_alertas_intencion_ram():
            self._registrar_alerta(alerta_ram["categoria"], alerta_ram["ventana"], alerta_ram["proceso"], detalle=str(alerta_ram.get("detalle", ""))); ultima = f"{alerta_ram['categoria']} ({alerta_ram['proceso']})"
        if self._ticks_transcurridos % 4 == 0:
            for etiqueta, proc in self.monitor_remotos.detectar_procesos_prohibidos():
                self._registrar_alerta(etiqueta, "Proceso en segundo plano", proc, detalle=f"Proceso restringido detectado en segundo plano: {proc}"); ultima = f"{etiqueta} ({proc})"
            self._vigilar_inactividad_y_pkt()
        hwnd = obtener_hwnd_activo()
        titulo, proceso = obtener_titulo_ventana(hwnd), obtener_proceso_de_ventana(hwnd)
        self._registrar_ventana_activa(titulo, proceso)
        nombre_inst = self.ruta_instrucciones.name if self.ruta_instrucciones else ""
        motivo, detalle = evaluar_alerta_entorno_con_detalle(titulo, proceso, self.palabras_extra, nombre_inst)
        if not motivo:
            self._ultima_alerta_key = ""; return ultima
        if f"{motivo}:{titulo}" != self._ultima_alerta_key:
            self._ultima_alerta_key = f"{motivo}:{titulo}"
            self._registrar_alerta(motivo, titulo, proceso, detalle=detalle); self._guardar_checkpoint("EN_CURSO")
        return f"{motivo} ({proceso})"

    def _vigilar_inactividad_y_pkt(self) -> None:
        if packet_tracer_esta_abierto():
            self._pt_visto_abierto = True
        elif self._pt_visto_abierto:
            self._pt_visto_abierto = False
            self._registrar_alerta("CIERRE_PREMATURO_PKT", "Packet Tracer cerrado antes de finalizar", "packettracer.exe")
        if (time.time() - self._ultimo_actividad_ts) >= INACTIVITY_ALERT_SECONDS and not self._inactividad_notificada:
            self._inactividad_notificada = True
            self._registrar_alerta("INACTIVIDAD_PROLONGADA", f"Más de {INACTIVITY_ALERT_SECONDS // 60} min sin comandos", "monitor_actividad", volcar=False)

    def _procesar_ordenes_remotas(self) -> None:
        if self.cliente_ws and self.cliente_ws.esta_conectado:
            return
        self._lanzar_consulta_asincrona(self._aplicar_orden_remota)

    def _guardar_checkpoint(self, estado_cierre: str) -> None:
        nuevos = self.recolector.extraer_eventos_nuevos()
        if nuevos:
            self._ultimo_actividad_ts, self._inactividad_notificada = time.time(), False
        anexar_eventos_jsonl(self.carpeta_estudiante, nuevos)
        guardar_checkpoint_estado({"estado": estado_cierre, "sesion": self.nombre_sesion, "estudiante": self.nombre_estudiante, "token": self.token_actual, "carpeta_salida": str(self.carpeta_estudiante), "hora_fin": self.app.hora_fin, "alertas_ventana": self.alertas_ventana, "historial_ventanas": self.historial_ventanas, "clips": self.buffer_video.clips_generados, "cierres_forzados": self.cierres_forzados})

    def _finalizar_examen(self, motivo_cierre: str = "FINALIZADO") -> None:
        if self.cliente_ws is not None: self.cliente_ws.detener()
        self.buffer_video.capturar_cuadro()
        guardado_ok, detalle_pkt = guardar_y_cerrar_packet_tracer_con_estado(self.ruta_pkt_asignado)
        self.buffer_video.capturar_cuadro()
        if not guardado_ok:
            self._registrar_alerta("PKT_NO_GUARDADO_O_INCOMPATIBLE", str(self.ruta_pkt_asignado or "Packet Tracer"), "gestor_pkt", volcar=False, detalle=detalle_pkt)
        self.recolector.detener(); restaurar_hosts(); self._resolver_portapapeles_seguro()
        archivos_pkt = listar_archivos_pkt(self.carpeta_estudiante)
        if not archivos_pkt: self._registrar_alerta("SIN_PKT", str(self.carpeta_trabajo), "verificador_pkt", volcar=False)
        self._guardar_checkpoint(motivo_cierre); limpiar_marca_sesion_activa()
        msg = consolidar_y_empaquetar_entrega(
            self.carpeta_estudiante, self.nombre_estudiante, self.token_actual, self.mac_estacion,
            motivo_cierre, self.alertas_ventana, self.historial_ventanas,
            self.buffer_video.clips_generados, self.cierres_forzados, archivos_pkt,
            motivo_anulacion=self.motivo_anulacion,
        )
        ruta_pkt = (self.carpeta_estudiante / archivos_pkt[0]) if archivos_pkt else None
        _ok, estado_subida = subir_evidencia_multipart(self.token_actual, self.carpeta_estudiante / "desarrollo_examen.json", self.carpeta_estudiante / f"entrega_{self.carpeta_estudiante.name}.zip", ruta_pkt)
        self.app.mostrar_fase_finalizacion(f"{msg}\n• Servidor: {estado_subida}", self.carpeta_estudiante, motivo_cierre != "ANULADO_POR_DOCENTE", self._salir)

    def _al_intentar_cerrar_ventana(self) -> None:
        if self.app.examen_activo or self.app.en_espera_vlsm:
            if self.app.examen_activo:
                self._registrar_alerta("INTENTO_CIERRE_VENTANA", "EVIDENS", Path(sys.executable).name); self._guardar_checkpoint("EN_CURSO")
            messagebox.showwarning("Acción Bloqueada", "El cierre está bloqueado durante la sesión de examen."); return
        self._salir()

    def _salir(self) -> None:
        if self.cliente_ws is not None: self.cliente_ws.detener()
        self.recolector.detener(); restaurar_hosts(); self.app.destroy()

def main() -> None:
    try: faulthandler.enable(open(obtener_directorio_base_evidencias() / "fallos.log", "a", encoding="utf-8"))
    except Exception: pass
    if "--desbloquear" in sys.argv:
        if not es_administrador() and relanzar_como_administrador(): sys.exit(0)
        restaurar_hosts(); limpiar_marca_sesion_activa(); sys.exit(0)
    if not es_administrador() and relanzar_como_administrador(): sys.exit(0)
    atexit.register(restaurar_hosts); OrquestadorAgente().iniciar()

if __name__ == "__main__": main()
