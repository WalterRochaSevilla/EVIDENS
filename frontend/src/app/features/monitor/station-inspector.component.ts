import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';

import { StationSummary } from '../../core/models/system.model';

interface GroupedAlert {
  motivo: string;
  count: number;
  lastHora: string;
  lastProceso: string;
  lastVentana: string;
}

@Component({
  selector: 'app-station-inspector',
  imports: [RouterLink],
  template: `
    <div class="insp-wrap">
      <div class="insp-head">
        <div>
          @if (seatLabel()) {
            <span class="ev-badge ev-badge-neutral">{{ seatLabel() }}</span>
          }
          <h3>{{ station().student_name }}</h3>
          <p class="muted">{{ station().vlsm_group }} · MAC: {{ station().station_mac || 'Sin MAC' }}</p>
        </div>
        <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="closed.emit()">×</button>
      </div>

      <div class="status-row">
        @if (station().status === 'annulled') {
          <span class="ev-badge ev-badge-danger">Examen anulado</span>
        } @else if (station().status === 'finished' || station().has_evidence) {
          <span class="ev-badge ev-badge-neutral">● Entregado / Finalizado</span>
        } @else if (station().is_online === false) {
          <span class="ev-badge ev-badge-offline">○ Desconectado (Offline)</span>
        } @else if (station().enabled_at) {
          <span class="ev-badge ev-badge-ok">● En examen (habilitado)</span>
        } @else {
          <span class="ev-badge ev-badge-warn">Esperando validación VLSM</span>
        }
      </div>

      @if (groupedAlerts().length > 0) {
        <section class="alerts-box">
          <h4>Alertas registradas ({{ station().alert_count }})</h4>
          <ul class="alert-list">
            @for (al of groupedAlerts(); track al.motivo) {
              <li>
                <div class="al-top">
                  <strong>{{ al.motivo }}</strong>
                  <span class="al-count">× {{ al.count }}</span>
                </div>
                <small>{{ al.lastHora }} · {{ al.lastProceso }} — {{ al.lastVentana }}</small>
              </li>
            }
          </ul>
        </section>
      } @else {
        <p class="muted ok-clean">Sin alertas de incidente registradas.</p>
      }

      <div class="actions-col">
        @if (!station().enabled_at && station().status !== 'finished' && station().status !== 'annulled') {
          <button type="button" class="ev-btn ev-btn-primary full" (click)="enableRequested.emit(station().token_id)">
            Validar VLSM y habilitar estación
          </button>
        }

        @if (station().enabled_at && station().status !== 'finished' && station().status !== 'annulled') {
          <button type="button" class="ev-btn ev-btn-primary full" (click)="finishRequested.emit(station().token_id)">
            Confirmar entrega y finalizar
          </button>
          <button type="button" class="ev-btn ev-btn-danger full" (click)="annulRequested.emit(station().token_id)">
            Anular examen del estudiante
          </button>
        }

        @if (station().has_evidence && station().evidence_id) {
          <a
            routerLink="/evidencias"
            [queryParams]="{ id: station().evidence_id }"
            class="ev-btn ev-btn-primary full"
          >
            Ver evidencia entregada
          </a>
        }
      </div>
    </div>
  `,
  styles: `
    .insp-wrap { display: flex; flex-direction: column; gap: 0.8rem; }
    .insp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; }
    h3 { margin: 0.25rem 0 0; font-size: 0.98rem; }
    h4 { margin: 0 0 0.45rem; font-size: 0.82rem; color: var(--ev-danger); }
    .muted { margin: 0.15rem 0 0; font-size: 0.8rem; color: var(--ev-muted); }
    .ok-clean { padding: 0.5rem 0.65rem; border-radius: 6px; background: var(--ev-surface-alt); }
    .status-row { display: flex; gap: 0.4rem; flex-wrap: wrap; }
    .ev-badge-danger { background: var(--ev-danger-bg); color: var(--ev-danger); border: 1px solid var(--ev-danger-border); }
    .ev-badge-offline { background: var(--ev-hover); color: var(--ev-muted); border: 1px dashed var(--ev-border-strong); }
    .alerts-box {
      padding: 0.7rem; border-radius: 7px;
      background: var(--ev-danger-bg); border: 1px solid var(--ev-danger-border);
    }
    .alert-list { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 0.45rem; max-height: 180px; overflow-y: auto; }
    .alert-list li { display: flex; flex-direction: column; gap: 2px; border-top: 1px solid var(--ev-danger-border); padding-top: 0.35rem; }
    .alert-list li:first-child { border-top: none; padding-top: 0; }
    .al-top { display: flex; justify-content: space-between; align-items: center; gap: 0.4rem; font-size: 0.78rem; color: var(--ev-danger); }
    .al-count { font-family: var(--ev-font-mono); font-weight: 700; }
    .alert-list small { font-size: 0.72rem; color: var(--ev-muted); word-break: break-word; }
    .actions-col { display: flex; flex-direction: column; gap: 0.45rem; }
    .time-row { display: flex; align-items: center; gap: 0.4rem; }
    .time-in { width: 68px; padding: 0.35rem 0.5rem; font-size: 0.82rem; }
    .full { width: 100%; }
  `,
})
export class StationInspectorComponent {
  readonly station = input.required<StationSummary>();
  readonly seatLabel = input<string | null>(null);

  readonly closed = output<void>();
  readonly enableRequested = output<number>();
  readonly finishRequested = output<number>();
  readonly annulRequested = output<number>();

  protected readonly groupedAlerts = computed<GroupedAlert[]>(() => {
    const raw = this.station().alerts ?? [];
    const map = new Map<string, GroupedAlert>();
    for (const item of raw) {
      const prev = map.get(item.motivo);
      if (prev) {
        prev.count += 1;
        prev.lastHora = item.hora;
        prev.lastProceso = item.proceso;
        prev.lastVentana = item.ventana;
      } else {
        map.set(item.motivo, {
          motivo: item.motivo,
          count: 1,
          lastHora: item.hora,
          lastProceso: item.proceso,
          lastVentana: item.ventana,
        });
      }
    }
    return Array.from(map.values());
  });
}
