import { Component, computed, effect, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { StationAlertItem, StationSummary } from '../../core/models/system.model';

interface GroupedAlert {
  motivo: string;
  count: number;
  lastHora: string;
  lastProceso: string;
  lastVentana: string;
  items: StationAlertItem[];
}

export interface AnnulRequestPayload {
  tokenId: number;
  motivo: string;
}

export interface ObservationRequestPayload {
  tokenId: number;
  texto: string;
}

@Component({
  selector: 'app-station-inspector',
  imports: [FormsModule, RouterLink],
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

      @if (station().annulment_reason) {
        <div class="annul-note">
          <strong>Motivo de anulación:</strong>
          <span>{{ station().annulment_reason }}</span>
        </div>
      }

      @if (vlsmContent()) {
        <section class="vlsm-box">
          <button
            type="button"
            class="vlsm-toggle"
            (click)="vlsmExpanded.set(!vlsmExpanded())"
            [attr.aria-expanded]="vlsmExpanded()"
          >
            <span>Requerimientos VLSM ({{ station().vlsm_group }})</span>
            <span class="chev">{{ vlsmExpanded() ? '▾' : '▸' }}</span>
          </button>
          @if (vlsmExpanded()) {
            <pre class="vlsm-pre">{{ vlsmContent() }}</pre>
          }
        </section>
      }

      @if (groupedAlerts().length > 0) {
        <section class="alerts-box">
          <h4>Alertas registradas ({{ station().alert_count }})</h4>
          <ul class="alert-list">
            @for (al of groupedAlerts(); track al.motivo) {
              <li>
                <button
                  type="button"
                  class="al-btn"
                  (click)="toggleAlert(al.motivo)"
                  [attr.aria-expanded]="expandedMotivo() === al.motivo"
                >
                  <div class="al-top">
                    <strong>{{ al.motivo }}</strong>
                    <span class="al-count">× {{ al.count }} {{ expandedMotivo() === al.motivo ? '▾' : '▸' }}</span>
                  </div>
                  <small>{{ al.lastHora }} · {{ al.lastProceso }} — {{ al.lastVentana }}</small>
                </button>
                @if (expandedMotivo() === al.motivo) {
                  <div class="al-detail">
                    @for (ev of al.items; track $index) {
                      <div class="al-ev-row">
                        <span class="al-ev-ts">[{{ ev.hora || '--:--:--' }}]</span>
                        <span>{{ ev.detalle || (ev.proceso + ' — ' + ev.ventana) }}</span>
                      </div>
                    }
                  </div>
                }
              </li>
            }
          </ul>
        </section>
      } @else {
        <p class="muted ok-clean">Sin alertas de incidente registradas.</p>
      }

      <section class="obs-box">
        <h5>Observaciones del docente ({{ station().observations?.length || 0 }})</h5>
        <div class="obs-form">
          <input
            class="ev-input obs-in"
            type="text"
            name="obsDraft"
            [ngModel]="obsDraft()"
            (ngModelChange)="obsDraft.set($event)"
            (keydown.enter)="submitObservation()"
            placeholder="Ej. 5 ptos menos, habló en clase..."
          />
          <button
            type="button"
            class="ev-btn ev-btn-ghost ev-btn-sm"
            [disabled]="!obsDraft().trim()"
            (click)="submitObservation()"
          >
            Agregar
          </button>
        </div>
        @if ((station().observations?.length || 0) > 0) {
          <ul class="obs-list">
            @for (nota of station().observations; track $index) {
              <li>
                <span class="obs-ts">[{{ nota.hora }}]</span>
                <span>{{ nota.texto }}</span>
              </li>
            }
          </ul>
        }
      </section>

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
        }

        @if (station().status !== 'finished' && station().status !== 'annulled') {
          @if (!showAnnulConfirm()) {
            <button type="button" class="ev-btn ev-btn-danger full" (click)="openAnnulBox()">
              Anular examen del estudiante
            </button>
          } @else {
            <div class="annul-confirm">
              <label class="annul-label" for="annul-reason-input">Motivo de anulación</label>
              <textarea
                id="annul-reason-input"
                class="ev-input annul-textarea"
                rows="2"
                name="annulDraft"
                [ngModel]="annulDraft()"
                (ngModelChange)="annulDraft.set($event)"
                placeholder="Ej. Habló con compañero / copia física"
              ></textarea>
              <div class="annul-btns">
                <button type="button" class="ev-btn ev-btn-danger ev-btn-sm" (click)="confirmAnnul()">
                  Confirmar anulación
                </button>
                <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="showAnnulConfirm.set(false)">
                  Cancelar
                </button>
              </div>
            </div>
          }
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
    .insp-wrap { display: flex; flex-direction: column; gap: 0.75rem; }
    .insp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; }
    h3 { margin: 0.25rem 0 0; font-size: 0.98rem; }
    h4 { margin: 0 0 0.4rem; font-size: 0.82rem; color: var(--ev-danger); }
    h5 { margin: 0 0 0.4rem; font-size: 0.78rem; color: var(--ev-text); }
    .muted { margin: 0.15rem 0 0; font-size: 0.8rem; color: var(--ev-muted); }
    .ok-clean { padding: 0.45rem 0.65rem; border-radius: 6px; background: var(--ev-surface-alt); }
    .status-row { display: flex; gap: 0.4rem; flex-wrap: wrap; }
    .ev-badge-danger { background: var(--ev-danger-bg); color: var(--ev-danger); border: 1px solid var(--ev-danger-border); }
    .ev-badge-offline { background: var(--ev-hover); color: var(--ev-muted); border: 1px dashed var(--ev-border-strong); }
    .annul-note {
      padding: 0.5rem 0.65rem; border-radius: 7px; font-size: 0.78rem;
      background: var(--ev-danger-bg); border: 1px solid var(--ev-danger-border); color: var(--ev-danger);
      display: flex; flex-direction: column; gap: 2px;
    }
    .vlsm-box { border: 1px solid var(--ev-accent-border); border-radius: 7px; background: var(--ev-accent-soft); overflow: hidden; }
    .vlsm-toggle {
      width: 100%; border: none; background: transparent; cursor: pointer; font-family: inherit;
      padding: 0.5rem 0.65rem; display: flex; justify-content: space-between; align-items: center;
      font-size: 0.78rem; font-weight: 700; color: var(--ev-accent); text-align: left;
    }
    .vlsm-pre {
      margin: 0; padding: 0.6rem 0.65rem; border-top: 1px solid var(--ev-accent-border);
      background: var(--ev-surface); color: var(--ev-text);
      font-family: var(--ev-font-mono); font-size: 0.74rem; line-height: 1.45;
      white-space: pre-wrap; max-height: 170px; overflow-y: auto;
    }
    .alerts-box { padding: 0.65rem; border-radius: 7px; background: var(--ev-danger-bg); border: 1px solid var(--ev-danger-border); }
    .alert-list { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 0.4rem; max-height: 190px; overflow-y: auto; }
    .alert-list li { display: flex; flex-direction: column; gap: 4px; border-top: 1px solid var(--ev-danger-border); padding-top: 0.35rem; }
    .alert-list li:first-child { border-top: none; padding-top: 0; }
    .al-btn { width: 100%; border: none; background: transparent; padding: 0; text-align: left; cursor: pointer; font-family: inherit; display: flex; flex-direction: column; gap: 2px; }
    .al-top { display: flex; justify-content: space-between; align-items: center; gap: 0.4rem; font-size: 0.78rem; color: var(--ev-danger); }
    .al-count { font-family: var(--ev-font-mono); font-weight: 700; }
    .alert-list small { font-size: 0.72rem; color: var(--ev-muted); word-break: break-word; }
    .al-detail { padding: 0.4rem 0.5rem; border-radius: 5px; background: var(--ev-surface); border: 1px solid var(--ev-danger-border); display: flex; flex-direction: column; gap: 0.25rem; }
    .al-ev-row { font-size: 0.72rem; color: var(--ev-text); word-break: break-word; line-height: 1.35; }
    .al-ev-ts { font-family: var(--ev-font-mono); font-weight: 700; color: var(--ev-danger); margin-right: 0.3rem; }
    .obs-box { padding: 0.65rem; border-radius: 7px; background: var(--ev-surface-alt); border: 1px solid var(--ev-border); }
    .obs-form { display: flex; gap: 0.35rem; align-items: center; }
    .obs-in { flex: 1; padding: 0.36rem 0.55rem; font-size: 0.78rem; }
    .obs-list { margin: 0.5rem 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 0.3rem; max-height: 120px; overflow-y: auto; font-size: 0.75rem; }
    .obs-list li { color: var(--ev-text); word-break: break-word; }
    .obs-ts { font-family: var(--ev-font-mono); font-weight: 700; color: var(--ev-accent); margin-right: 0.35rem; }
    .actions-col { display: flex; flex-direction: column; gap: 0.45rem; }
    .annul-confirm {
      padding: 0.65rem; border-radius: 7px; background: var(--ev-danger-bg); border: 1px solid var(--ev-danger-border);
      display: flex; flex-direction: column; gap: 0.45rem;
    }
    .annul-label { font-size: 0.76rem; font-weight: 700; color: var(--ev-danger); }
    .annul-textarea { font-size: 0.78rem; padding: 0.4rem 0.55rem; resize: vertical; }
    .annul-btns { display: flex; gap: 0.4rem; flex-wrap: wrap; }
    .full { width: 100%; }
  `,
})
export class StationInspectorComponent {
  readonly station = input.required<StationSummary>();
  readonly seatLabel = input<string | null>(null);
  readonly vlsmContent = input<string>('');

  readonly closed = output<void>();
  readonly enableRequested = output<number>();
  readonly finishRequested = output<number>();
  readonly annulRequested = output<AnnulRequestPayload>();
  readonly observationRequested = output<ObservationRequestPayload>();

  protected readonly vlsmExpanded = signal<boolean>(false);
  protected readonly expandedMotivo = signal<string | null>(null);
  protected readonly obsDraft = signal<string>('');
  protected readonly showAnnulConfirm = signal<boolean>(false);
  protected readonly annulDraft = signal<string>('');

  constructor() {
    effect(() => {
      this.station().token_id;
      this.showAnnulConfirm.set(false);
      this.annulDraft.set('');
      this.obsDraft.set('');
    });
  }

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
        prev.items.push(item);
      } else {
        map.set(item.motivo, {
          motivo: item.motivo,
          count: 1,
          lastHora: item.hora,
          lastProceso: item.proceso,
          lastVentana: item.ventana,
          items: [item],
        });
      }
    }
    return Array.from(map.values());
  });

  protected toggleAlert(motivo: string): void {
    this.expandedMotivo.update((curr) => (curr === motivo ? null : motivo));
  }

  protected submitObservation(): void {
    const clean = this.obsDraft().trim();
    if (!clean) return;
    this.observationRequested.emit({ tokenId: this.station().token_id, texto: clean });
    this.obsDraft.set('');
  }

  protected openAnnulBox(): void {
    this.showAnnulConfirm.set(true);
    this.annulDraft.set('');
  }

  protected confirmAnnul(): void {
    this.annulRequested.emit({
      tokenId: this.station().token_id,
      motivo: this.annulDraft().trim() || 'Anulado por el docente.',
    });
    this.showAnnulConfirm.set(false);
    this.annulDraft.set('');
  }
}
