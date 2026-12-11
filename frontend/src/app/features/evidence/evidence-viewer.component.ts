import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';

import { EvidenceItem } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';

interface DeviceCommandsView {
  device: string;
  commands: string[];
}

interface AlertEventView {
  hora: string;
  motivo: string;
  proceso: string;
  ventana: string;
}

@Component({
  selector: 'app-evidence-viewer',
  template: `
    <section class="head">
      <div>
        <h1>Evidencias</h1>
        <p class="muted">
          Entregas recibidas en tiempo real organizadas por sesión de examen (no requiere esperar al cierre global).
        </p>
      </div>
      <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="sessionService.loadEvidences()">
        Actualizar entregas
      </button>
    </section>

    @if (sessionService.evidenceGroups().length === 0) {
      <div class="ev-card empty">
        <p><strong>No hay evidencias recibidas todavía.</strong></p>
        <p class="muted">
          En cuanto un estudiante finalice o el docente confirme su entrega, su paquete aparecerá aquí al instante.
        </p>
      </div>
    } @else {
      <div class="ev-layout">
        <div class="sessions-col">
          @for (group of sessionService.evidenceGroups(); track group.session_id) {
            <section class="ev-card session-group">
              <header class="group-head">
                <div>
                  <strong>{{ group.session_name }}</strong>
                  <p class="muted">{{ group.evidences.length }} entrega(s) recibida(s)</p>
                </div>
                @if (group.is_active) {
                  <span class="ev-badge ev-badge-ok">● En curso</span>
                } @else {
                  <span class="ev-badge ev-badge-neutral">Finalizada</span>
                }
              </header>

              <div class="student-rows">
                @for (ev of group.evidences; track ev.id) {
                  <button
                    type="button"
                    class="student-btn"
                    [class.selected]="selectedEvidence()?.id === ev.id"
                    (click)="selectedId.set(ev.id)"
                  >
                    <div class="st-left">
                      <strong>{{ ev.student_name }}</strong>
                      <small class="muted">
                        {{ ev.vlsm_group }} · {{ ev.devices_count }} equipos · {{ ev.total_commands }} cmds
                      </small>
                    </div>
                    <div class="st-badges">
                      @if (ev.total_alerts > 0) {
                        <span class="ev-badge alert-chip">⚠ {{ ev.total_alerts }}</span>
                      }
                      <span class="ev-badge ev-badge-neutral">{{ ev.estado_sesion }}</span>
                    </div>
                  </button>
                }
              </div>
            </section>
          }
        </div>

        <aside class="ev-card detail-col">
          @if (selectedEvidence(); as current) {
            <div class="detail-head">
              <div>
                <h2>{{ current.student_name }}</h2>
                <p class="muted">
                  {{ current.session_name }} · {{ current.vlsm_group }} · MAC: {{ current.station_mac || 'N/A' }}
                </p>
              </div>
              <div class="dl-actions">
                @if (current.has_zip) {
                  <a [href]="sessionService.getDownloadUrl(current.id, 'zip')" class="ev-btn ev-btn-primary ev-btn-sm">
                    Descargar .ZIP
                  </a>
                }
                @if (current.has_pkt) {
                  <a [href]="sessionService.getDownloadUrl(current.id, 'pkt')" class="ev-btn ev-btn-ghost ev-btn-sm">
                    Descargar .PKT
                  </a>
                }
              </div>
            </div>

            <div class="hash-box">
              <span class="hash-label">Integridad SHA-256 (JSON verificado):</span>
              <code>{{ current.sha256 }}</code>
            </div>

            @if (selectedAlerts().length > 0) {
              <section class="sub-block">
                <h3>Alertas e incidentes ({{ selectedAlerts().length }})</h3>
                <ul class="alerts-list">
                  @for (al of selectedAlerts(); track $index) {
                    <li>
                      <strong>[{{ al.hora }}] {{ al.motivo }}</strong>
                      <small>{{ al.proceso }} — {{ al.ventana }}</small>
                    </li>
                  }
                </ul>
              </section>
            }

            <section class="sub-block">
              <h3>Comandos Cisco IOS por dispositivo</h3>
              @if (selectedDevices().length === 0) {
                <p class="muted">No se registraron comandos CLI en Packet Tracer.</p>
              } @else {
                <div class="devices-stack">
                  @for (dev of selectedDevices(); track dev.device) {
                    <article class="dev-card">
                      <header class="dev-head">
                        <strong>{{ dev.device }}</strong>
                        <span class="ev-badge ev-badge-neutral">{{ dev.commands.length }} cmds</span>
                      </header>
                      <pre class="cmd-pre">{{ dev.commands.join('\n') }}</pre>
                    </article>
                  }
                </div>
              }
            </section>
          } @else {
            <p class="muted">Seleccione una entrega para revisar sus comandos, alertas e integridad SHA-256.</p>
          }
        </aside>
      </div>
    }
  `,
  styles: `
    .head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1.15rem; flex-wrap: wrap; }
    h1 { margin: 0; font-size: 1.45rem; }
    h2 { margin: 0; font-size: 1.08rem; }
    h3 { margin: 0 0 0.55rem; font-size: 0.9rem; }
    .muted { margin: 0.2rem 0 0; color: var(--ev-muted); font-size: 0.83rem; }
    .empty { text-align: center; padding: 2.75rem 1.5rem; }
    .ev-layout { display: grid; grid-template-columns: minmax(290px, 0.9fr) minmax(0, 1.35fr); gap: 1rem; align-items: start; }
    .sessions-col { display: flex; flex-direction: column; gap: 0.85rem; }
    .session-group { display: flex; flex-direction: column; gap: 0.7rem; }
    .group-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; }
    .student-rows { display: flex; flex-direction: column; gap: 0.45rem; }
    .student-btn {
      width: 100%; text-align: left; cursor: pointer; font-family: inherit;
      padding: 0.65rem 0.75rem; border-radius: 7px;
      border: 1px solid var(--ev-border); background: var(--ev-surface-alt); color: var(--ev-text);
      display: flex; justify-content: space-between; align-items: center; gap: 0.6rem; flex-wrap: wrap;
    }
    .student-btn:hover, .student-btn.selected { border-color: var(--ev-accent); background: var(--ev-accent-soft); }
    .st-left { display: flex; flex-direction: column; min-width: 0; }
    .st-badges { display: flex; gap: 0.35rem; flex-wrap: wrap; }
    .alert-chip { background: var(--ev-danger-bg); color: var(--ev-danger); border: 1px solid var(--ev-danger-border); }
    .detail-col { display: flex; flex-direction: column; gap: 0.95rem; }
    .detail-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.75rem; flex-wrap: wrap; }
    .dl-actions { display: flex; gap: 0.45rem; flex-wrap: wrap; }
    .hash-box {
      padding: 0.65rem 0.8rem; border-radius: 7px; background: var(--ev-surface-alt);
      border: 1px solid var(--ev-border); display: flex; flex-direction: column; gap: 0.25rem;
    }
    .hash-label { font-size: 0.74rem; font-weight: 600; color: var(--ev-muted); }
    .hash-box code { font-family: var(--ev-font-mono); font-size: 0.74rem; word-break: break-all; color: var(--ev-accent); }
    .sub-block { display: flex; flex-direction: column; gap: 0.4rem; }
    .alerts-list { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 0.4rem; }
    .alerts-list li {
      padding: 0.5rem 0.65rem; border-radius: 6px;
      background: var(--ev-danger-bg); border: 1px solid var(--ev-danger-border);
      display: flex; flex-direction: column; font-size: 0.8rem; color: var(--ev-danger);
    }
    .alerts-list small { color: var(--ev-muted); font-size: 0.74rem; }
    .devices-stack { display: flex; flex-direction: column; gap: 0.65rem; }
    .dev-card { border: 1px solid var(--ev-border); border-radius: 7px; padding: 0.7rem; background: var(--ev-surface-alt); }
    .dev-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.45rem; font-size: 0.85rem; }
    .cmd-pre {
      margin: 0; font-family: var(--ev-font-mono); font-size: 0.76rem; color: var(--ev-text);
      white-space: pre-wrap; max-height: 220px; overflow-y: auto;
    }
    @media (max-width: 960px) {
      .ev-layout { grid-template-columns: 1fr; }
    }
  `,
})
export class EvidenceViewerComponent implements OnInit {
  protected readonly sessionService = inject(ExamSessionService);
  private readonly route = inject(ActivatedRoute);

  protected readonly selectedId = signal<number | null>(null);

  protected readonly allEvidences = computed<EvidenceItem[]>(() =>
    this.sessionService.evidenceGroups().flatMap((g) => g.evidences)
  );

  protected readonly selectedEvidence = computed<EvidenceItem | null>(() => {
    const list = this.allEvidences();
    if (list.length === 0) return null;
    const id = this.selectedId();
    return (id ? list.find((e) => e.id === id) : null) ?? list[0];
  });

  protected readonly selectedDevices = computed<DeviceCommandsView[]>(() => {
    const keylog = this.selectedEvidence()?.keylog;
    const raw = keylog && typeof keylog['dispositivos'] === 'object' ? (keylog['dispositivos'] as Record<string, unknown>) : null;
    if (!raw) return [];
    return Object.entries(raw).map(([device, cmds]) => ({
      device,
      commands: Array.isArray(cmds) ? cmds.map((c) => String(c)) : [],
    }));
  });

  protected readonly selectedAlerts = computed<AlertEventView[]>(() => {
    const keylog = this.selectedEvidence()?.keylog;
    const crono = keylog && Array.isArray(keylog['cronologia']) ? keylog['cronologia'] : [];
    return crono
      .filter((item): item is Record<string, unknown> => typeof item === 'object' && item !== null && item['tipo'] === 'alerta')
      .map((al) => ({
        hora: String(al['hora'] ?? ''),
        motivo: String(al['motivo'] ?? 'ALERTA'),
        proceso: String(al['proceso'] ?? ''),
        ventana: String(al['ventana'] ?? ''),
      }));
  });

  ngOnInit(): void {
    const queryId = Number(this.route.snapshot.queryParamMap.get('id'));
    if (queryId > 0) this.selectedId.set(queryId);
    this.sessionService.loadEvidences();
  }
}
