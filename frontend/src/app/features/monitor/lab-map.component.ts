import { Component, computed, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  OccupiedSeat,
  buildDisambiguatedLabels,
  mapStationsToLabSeats,
} from '../../core/data/lab-layout';
import { StationSummary, VlsmGroup } from '../../core/models/system.model';
import {
  AnnulRequestPayload,
  ObservationRequestPayload,
  StationInspectorComponent,
} from './station-inspector.component';

const MAC_MAP_KEY = 'evidens_lab_mac_map';

@Component({
  selector: 'app-lab-map',
  imports: [FormsModule, StationInspectorComponent],
  template: `
    <div class="map-shell">
      <div class="map-stage ev-card">
        <div class="legend-bar">
          <span><strong>Plano del Laboratorio</strong> (30 estaciones)</span>
          <div class="legend-items">
            <span class="leg"><i class="dot free"></i> Libre</span>
            <span class="leg"><i class="dot wait"></i> VLSM</span>
            <span class="leg"><i class="dot ok"></i> En examen</span>
            <span class="leg"><i class="dot alert"></i> Con alertas</span>
            <span class="leg"><i class="dot offline"></i> Offline</span>
            <span class="leg"><i class="dot done"></i> Entregado</span>
          </div>
        </div>

        <div class="blueprint">
          <svg viewBox="0 0 1000 620" class="room-svg" aria-hidden="true">
            <rect x="16" y="14" width="968" height="592" rx="14" class="room-wall" />
            <rect x="678" y="42" width="234" height="66" rx="8" class="desk-shape" />
            <text x="692" y="79" class="table-label-left">ESCRITORIO DOCENTE</text>

            <path d="M 96 202 A 128 54 0 0 1 334 202" class="table-arc" />
            <path d="M 96 232 A 128 54 0 0 0 334 232" class="table-arc" />
            <text x="215" y="221" class="table-label">MESAS 1 — 2</text>

            <path d="M 96 456 A 128 54 0 0 1 334 456" class="table-arc" />
            <path d="M 96 486 A 128 54 0 0 0 334 486" class="table-arc" />
            <text x="215" y="475" class="table-label">MESAS 3 — 4</text>

            <path
              d="M 500 182 C 556 182 574 252 544 316 C 534 338 534 352 544 374 C 574 438 556 508 500 508 C 444 508 426 438 456 374 C 466 352 466 338 456 316 C 426 252 444 182 500 182 Z"
              class="peanut-shape"
            />
            <text x="500" y="344" class="table-label">MESA CENTRAL</text>
            <text x="500" y="362" class="table-sub">LAPTOPS (5)</text>

            <path d="M 666 218 A 128 54 0 0 1 904 218" class="table-arc" />
            <path d="M 666 248 A 128 54 0 0 0 904 248" class="table-arc" />
            <text x="785" y="237" class="table-label">MESAS 5 — 6</text>

            <path d="M 666 460 A 128 54 0 0 1 904 460" class="table-arc" />
            <path d="M 666 490 A 128 54 0 0 0 904 490" class="table-arc" />
            <text x="785" y="479" class="table-label">MESAS 7 — 8</text>
          </svg>

          @for (item of seatsWithStatus(); track item.seat.id) {
            <button
              type="button"
              class="seat-node"
              [class]="seatStatusClass(item)"
              [class.selected]="selectedSeatId() === item.seat.id"
              [style.left.%]="item.seat.xPct"
              [style.top.%]="item.seat.yPct"
              (click)="selectSeat(item)"
              [title]="seatTooltip(item)"
            >
              <span class="seat-code">{{ item.seat.label }}</span>
              @if (item.station; as st) {
                <span class="seat-student">{{ displayLabels().get(st.token_id) || st.student_name }}</span>
                @if ((st.alert_count || 0) > 0) {
                  <span class="alert-pip">⚠ {{ st.alert_count }}</span>
                } @else if (st.is_online === false && st.status !== 'finished' && !st.has_evidence && st.status !== 'annulled') {
                  <span class="offline-pip">OFF</span>
                }
              }
            </button>
          }
        </div>
      </div>

      <aside class="ev-card inspector">
        @if (selectedItem(); as current) {
          @if (current.station; as st) {
            <app-station-inspector
              [station]="st"
              [seatLabel]="current.seat.id + ' · ' + zoneLabel(current.seat.zone)"
              [vlsmContent]="vlsmContentFor(st.vlsm_group)"
              (closed)="selectedSeatId.set(null)"
              (enableRequested)="enableRequested.emit($event)"
              (finishRequested)="finishRequested.emit($event)"
              (annulRequested)="annulRequested.emit($event)"
              (observationRequested)="observationRequested.emit($event)"
            />
          } @else {
            <div class="insp-head">
              <div>
                <span class="ev-badge ev-badge-neutral">{{ zoneLabel(current.seat.zone) }}</span>
                <h3>Estación {{ current.seat.id }}</h3>
              </div>
              <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="selectedSeatId.set(null)">×</button>
            </div>
            <p class="muted">Estación libre. Ningún estudiante conectado en este puesto.</p>
          }

          @if (current.seat.zone !== 'laptop') {
            <div class="mac-bind">
              <label class="field">
                <span>MAC fija del equipo (opcional)</span>
                <input
                  class="ev-input mono"
                  name="macDraft"
                  [ngModel]="macDraft()"
                  (ngModelChange)="macDraft.set($event)"
                  placeholder="AA:BB:CC:DD:EE:FF"
                />
              </label>
              <div class="mac-actions">
                <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="saveMac(current.seat.id)">
                  Guardar MAC
                </button>
                @if (current.station?.station_mac) {
                  <button
                    type="button"
                    class="ev-btn ev-btn-ghost ev-btn-sm"
                    (click)="macDraft.set(current.station?.station_mac || ''); saveMac(current.seat.id)"
                  >
                    Fijar MAC aquí
                  </button>
                }
              </div>
            </div>
          }
        } @else {
          <h3>Detalle de estación</h3>
          <p class="muted">
            Seleccione cualquier puesto del plano para ver alertas detalladas, confirmar entrega, ajustar tiempo, anular o abrir la evidencia entregada.
          </p>
        }
      </aside>
    </div>
  `,
  styles: `
    .map-shell { display: grid; grid-template-columns: minmax(0, 1fr) 330px; gap: 1rem; align-items: start; }
    .map-stage { padding: 1rem; overflow: hidden; }
    .legend-bar {
      display: flex; justify-content: space-between; align-items: center;
      gap: 0.75rem; flex-wrap: wrap; margin-bottom: 0.75rem; font-size: 0.8rem; color: var(--ev-muted);
    }
    .legend-bar strong { color: var(--ev-text); }
    .legend-items { display: flex; gap: 0.7rem; flex-wrap: wrap; }
    .leg { display: inline-flex; align-items: center; gap: 0.3rem; font-size: 0.75rem; }
    .dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; border: 1px solid var(--ev-border-strong); }
    .dot.free { background: var(--ev-surface-alt); }
    .dot.wait { background: #f59e0b; border-color: #d97706; }
    .dot.ok { background: var(--ev-accent); border-color: var(--ev-accent); }
    .dot.alert { background: #dc2626; border-color: #b91c1c; }
    .dot.offline { background: var(--ev-surface); border-style: dashed; border-color: #64748b; }
    .dot.done { background: #64748b; border-color: #475569; }
    .blueprint { position: relative; width: 100%; aspect-ratio: 1000 / 620; }
    .room-svg { width: 100%; height: 100%; display: block; }
    .room-wall { fill: var(--ev-surface-alt); stroke: var(--ev-border-strong); stroke-width: 2; }
    .desk-shape, .peanut-shape { fill: var(--ev-surface); stroke: var(--ev-border-strong); stroke-width: 2.2; }
    .table-arc { fill: none; stroke: var(--ev-border-strong); stroke-width: 2.8; stroke-linecap: round; }
    .table-label { fill: var(--ev-muted); font-size: 12px; font-weight: 700; text-anchor: middle; letter-spacing: 0.05em; font-family: var(--ev-font-sans); }
    .table-label-left { fill: var(--ev-muted); font-size: 11px; font-weight: 700; text-anchor: start; letter-spacing: 0.04em; font-family: var(--ev-font-sans); }
    .table-sub { fill: var(--ev-muted); font-size: 10px; text-anchor: middle; font-family: var(--ev-font-mono); }
    .seat-node {
      position: absolute; transform: translate(-50%, -50%);
      min-width: 7%; max-width: 11.5%; padding: 0.22rem 0.35rem;
      border-radius: 6px; border: 1.5px solid var(--ev-border-strong);
      background: var(--ev-surface); color: var(--ev-text);
      display: flex; flex-direction: column; align-items: center; gap: 1px;
      cursor: pointer; font-family: var(--ev-font-sans);
      transition: transform 0.12s ease, border-color 0.12s ease, box-shadow 0.12s ease;
    }
    .seat-node:hover { transform: translate(-50%, -50%) scale(1.06); border-color: var(--ev-accent); z-index: 5; }
    .seat-node.selected { box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.35); z-index: 6; }
    .seat-node.status-wait { background: var(--ev-warn-bg); border-color: #d97706; color: var(--ev-warn); }
    .seat-node.status-ok { background: var(--ev-accent); border-color: var(--ev-accent); color: #ffffff; }
    .seat-node.status-alert { background: #dc2626; border-color: #991b1b; color: #ffffff; }
    .seat-node.status-offline { background: var(--ev-surface-alt); border: 1.5px dashed #64748b; color: var(--ev-muted); opacity: 0.85; }
    .seat-node.status-done { background: #64748b; border-color: #475569; color: #f8fafc; opacity: 0.92; }
    .seat-code { font-size: clamp(0.56rem, 0.76vw, 0.7rem); font-weight: 700; line-height: 1.1; }
    .seat-student { font-size: clamp(0.52rem, 0.68vw, 0.65rem); max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .alert-pip {
      position: absolute; top: -7px; right: -7px;
      padding: 0 4px; border-radius: 999px; font-size: 0.58rem; font-weight: 700;
      background: #991b1b; color: #ffffff; border: 1.5px solid var(--ev-surface);
    }
    .offline-pip {
      position: absolute; top: -7px; right: -7px;
      padding: 0 4px; border-radius: 999px; font-size: 0.54rem; font-weight: 700;
      background: #475569; color: #ffffff; border: 1.5px solid var(--ev-surface);
    }
    .inspector { display: flex; flex-direction: column; gap: 0.85rem; }
    .insp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.5rem; }
    .inspector h3 { margin: 0.25rem 0 0; font-size: 1rem; }
    .muted { margin: 0; font-size: 0.82rem; color: var(--ev-muted); line-height: 1.45; }
    .mac-bind { border-top: 1px solid var(--ev-border); padding-top: 0.75rem; display: flex; flex-direction: column; gap: 0.5rem; }
    .field { display: flex; flex-direction: column; gap: 0.3rem; font-size: 0.78rem; font-weight: 600; }
    .mono { font-family: var(--ev-font-mono); font-size: 0.8rem; text-transform: uppercase; }
    .mac-actions { display: flex; gap: 0.4rem; flex-wrap: wrap; }
    @media (max-width: 1120px) {
      .map-shell { grid-template-columns: 1fr; }
    }
  `,
})
export class LabMapComponent {
  readonly stations = input<readonly StationSummary[]>([]);
  readonly vlsmGroups = input<readonly VlsmGroup[]>([]);
  readonly enableRequested = output<number>();
  readonly finishRequested = output<number>();
  readonly annulRequested = output<AnnulRequestPayload>();
  readonly observationRequested = output<ObservationRequestPayload>();

  protected readonly seatMacMap = signal<Record<string, string>>(this.loadMacMap());
  protected readonly selectedSeatId = signal<string | null>(null);
  protected readonly macDraft = signal<string>('');

  protected readonly seatsWithStatus = computed(() =>
    mapStationsToLabSeats(this.stations(), this.seatMacMap())
  );
  protected readonly displayLabels = computed(() => buildDisambiguatedLabels(this.stations()));

  protected readonly selectedItem = computed(() => {
    const id = this.selectedSeatId();
    return id ? (this.seatsWithStatus().find((s) => s.seat.id === id) ?? null) : null;
  });

  protected selectSeat(item: OccupiedSeat): void {
    this.selectedSeatId.set(item.seat.id);
    this.macDraft.set(item.boundMac ?? '');
  }

  protected seatStatusClass(item: OccupiedSeat): string {
    const st = item.station;
    if (!st) return '';
    if (st.status === 'finished' || st.has_evidence) return 'status-done';
    if (st.status === 'annulled' || (st.alert_count || 0) > 0) return 'status-alert';
    if (st.is_online === false) return 'status-offline';
    return st.enabled_at ? 'status-ok' : 'status-wait';
  }

  protected saveMac(seatId: string): void {
    const clean = this.macDraft().trim().toUpperCase();
    const next = { ...this.seatMacMap() };
    if (clean) next[seatId] = clean;
    else delete next[seatId];
    this.seatMacMap.set(next);
    try {
      localStorage.setItem(MAC_MAP_KEY, JSON.stringify(next));
    } catch {
      // Ignorar si almacenamiento local no está disponible
    }
  }

  protected seatTooltip(item: OccupiedSeat): string {
    if (!item.station) return `${item.seat.id} — Libre`;
    const alerts = item.station.alert_count ? ` · ⚠ ${item.station.alert_count} alertas` : '';
    return `${item.seat.id}: ${item.station.student_name} (${item.station.vlsm_group}${alerts})`;
  }

  protected vlsmContentFor(groupName: string): string {
    return this.vlsmGroups().find((g) => g.name === groupName)?.content ?? '';
  }

  protected zoneLabel(zone: 'fija' | 'laptop' | 'docente'): string {
    if (zone === 'laptop') return 'Mesa Central · Laptop';
    if (zone === 'docente') return 'Escritorio Docente';
    return 'Estación Fija';
  }

  private loadMacMap(): Record<string, string> {
    try {
      const raw = localStorage.getItem(MAC_MAP_KEY);
      return raw ? (JSON.parse(raw) as Record<string, string>) : {};
    } catch {
      return {};
    }
  }
}
