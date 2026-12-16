import { Component, OnDestroy, OnInit, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { StationSummary } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';
import { formatDuration } from '../../core/services/vlsm-parser';
import { LabMapComponent } from './lab-map.component';
import { StationInspectorComponent } from './station-inspector.component';

type MonitorViewMode = 'map' | 'grid' | 'list';

@Component({
  selector: 'app-live-monitor',
  imports: [FormsModule, RouterLink, LabMapComponent, StationInspectorComponent],
  template: `
    <section class="head">
      <div>
        <h1>Monitor en Vivo</h1>
        @if (sessionService.activeSession(); as session) {
          <p class="muted">
            {{ session.name }} · {{ formatDuration(session.duration_minutes) }} · Token:
            <strong class="mono">{{ session.general_token }}</strong>
          </p>
        } @else {
          <p class="muted">Supervisión de estaciones y plano del laboratorio de Redes de Computadoras I.</p>
        }
      </div>

      <div class="head-controls">
        <div class="view-switch" role="group" aria-label="Modo de visualización">
          <button type="button" class="ev-btn ev-btn-sm" [class.ev-btn-primary]="viewMode() === 'map'" [class.ev-btn-ghost]="viewMode() !== 'map'" (click)="viewMode.set('map')">
            Ver mapa
          </button>
          <button type="button" class="ev-btn ev-btn-sm" [class.ev-btn-primary]="viewMode() === 'grid'" [class.ev-btn-ghost]="viewMode() !== 'grid'" (click)="viewMode.set('grid')">
            Cuadrícula
          </button>
          <button type="button" class="ev-btn ev-btn-sm" [class.ev-btn-primary]="viewMode() === 'list'" [class.ev-btn-ghost]="viewMode() !== 'list'" (click)="viewMode.set('list')">
            Lista
          </button>
        </div>

        @if (sessionService.activeSession(); as session) {
          <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="sessionService.loadStations(session.id)">
            Actualizar
          </button>
        }
      </div>
    </section>

    @if (sessionService.activeSession(); as session) {
      <section class="ev-card timer-banner" [class.timer-low]="sessionService.remainingSeconds() <= 300">
        <div class="timer-left">
          <span class="timer-kicker">Tiempo restante del aula</span>
          <strong class="monitor-clock">{{ sessionService.formattedCountdown() }}</strong>
        </div>
        <div class="time-ctrl" title="Ajustar tiempo global a toda la sesión">
          <input
            class="ev-input time-in"
            type="number"
            min="1"
            max="120"
            name="globalDeltaMin"
            [ngModel]="deltaMinutes()"
            (ngModelChange)="deltaMinutes.set(+$event || 5)"
            aria-label="Minutos a ajustar"
          />
          <span class="min-unit">min</span>
          <button type="button" class="ev-btn ev-btn-primary ev-btn-sm" (click)="applyGlobalTime(session.id, 1)">
            + Aumentar
          </button>
          <button type="button" class="ev-btn ev-btn-danger ev-btn-sm" (click)="applyGlobalTime(session.id, -1)">
            − Reducir
          </button>
        </div>
      </section>

      <div class="stats-strip">
        <span class="ev-badge" [class.ev-badge-ok]="sessionService.wsConnected()" [class.ev-badge-neutral]="!sessionService.wsConnected()">
          {{ sessionService.wsConnected() ? '● En vivo (WS)' : '↻ Respaldo HTTP' }}
        </span>
        <span class="ev-badge ev-badge-neutral">Conectadas: {{ sessionService.stations().length }}</span>
        <span class="ev-badge ev-badge-warn">Esperando VLSM: {{ pendingCount() }}</span>
        <span class="ev-badge ev-badge-ok">En examen: {{ activeCount() }}</span>
        <span class="ev-badge ev-badge-neutral">Entregadas: {{ finishedCount() }}</span>
        @if (offlineCount() > 0) {
          <span class="ev-badge offline-chip">○ Desconectadas: {{ offlineCount() }}</span>
        }
        @if (alertStationsCount() > 0) {
          <span class="ev-badge alert-chip">⚠ Con alertas: {{ alertStationsCount() }}</span>
        }
      </div>

      @if (viewMode() === 'map') {
        <app-lab-map
          [stations]="sessionService.stations()"
          [vlsmGroups]="session.vlsm_groups"
          (enableRequested)="sessionService.enableStation($event)"
          (finishRequested)="sessionService.finishStation($event)"
          (annulRequested)="sessionService.annulStation($event.tokenId, $event.motivo)"
          (observationRequested)="sessionService.addStationObservation($event.tokenId, $event.texto)"
        />
      } @else if (sessionService.stations().length === 0) {
        <div class="ev-card empty">
          <p><strong>Ninguna estación conectada aún.</strong></p>
          <p class="muted">
            Cuando un estudiante ingrese el token <strong class="mono">{{ session.general_token }}</strong>
            y su nombre desde el cliente portable, aparecerá aquí.
          </p>
        </div>
      } @else {
        <div class="list-workspace">
          <div [class]="viewMode() === 'grid' ? 'stations-grid' : 'stations-list'">
            @for (st of sessionService.stations(); track st.token_id) {
              <button
                type="button"
                class="ev-card station-card"
                [class.card-alert]="(st.alert_count || 0) > 0 && st.status !== 'finished'"
                [class.card-offline]="st.is_online === false && st.status !== 'finished' && !st.has_evidence && st.status !== 'annulled'"
                [class.card-done]="st.status === 'finished' || st.has_evidence"
                [class.card-selected]="selectedTokenId() === st.token_id"
                (click)="selectedTokenId.set(st.token_id)"
              >
                <div class="card-info">
                  <strong>{{ st.student_name }}</strong>
                  <p class="muted">{{ st.vlsm_group }} · MAC: {{ st.station_mac || 'Sin MAC' }}</p>
                </div>
                <div class="row-actions">
                  @if ((st.alert_count || 0) > 0) {
                    <span class="ev-badge alert-chip">⚠ {{ st.alert_count }} alerta(s)</span>
                  }
                  @if (st.status === 'annulled') {
                    <span class="ev-badge alert-chip">Anulado</span>
                  } @else if (st.status === 'finished' || st.has_evidence) {
                    <span class="ev-badge ev-badge-neutral">● Entregado</span>
                  } @else if (st.is_online === false) {
                    <span class="ev-badge offline-chip">○ Desconectado</span>
                  } @else if (st.enabled_at) {
                    <span class="ev-badge ev-badge-ok">● Habilitado</span>
                  } @else {
                    <span class="ev-badge ev-badge-warn">Esperando VLSM</span>
                  }
                </div>
              </button>
            }
          </div>

          @if (selectedStation(); as current) {
            <aside class="ev-card side-insp">
              <app-station-inspector
                [station]="current"
                [vlsmContent]="vlsmContentFor(current.vlsm_group)"
                (closed)="selectedTokenId.set(null)"
                (enableRequested)="sessionService.enableStation($event)"
                (finishRequested)="sessionService.finishStation($event)"
                (annulRequested)="sessionService.annulStation($event.tokenId, $event.motivo)"
                (observationRequested)="sessionService.addStationObservation($event.tokenId, $event.texto)"
              />
            </aside>
          }
        </div>
      }
    } @else {
      @if (viewMode() === 'map') {
        <div class="notice-bar">
          <span>No hay sesión activa. Vista previa del plano del laboratorio (puede pre-registrar MACs fijas).</span>
          <a routerLink="/sesiones" class="ev-btn ev-btn-primary ev-btn-sm">Crear sesión</a>
        </div>
        <app-lab-map [stations]="[]" />
      } @else {
        <div class="ev-card empty">
          <p><strong>No hay ninguna sesión de examen activa.</strong></p>
          <a routerLink="/sesiones" class="ev-btn ev-btn-primary mt">Crear sesión</a>
        </div>
      }
    }
  `,
  styles: `
    .head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
    h1 { margin: 0; font-size: 1.45rem; }
    .muted { margin: 0.25rem 0 0; color: var(--ev-muted); font-size: 0.85rem; }
    .mono { font-family: var(--ev-font-mono); }
    .head-controls { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
    .timer-banner {
      display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap;
      padding: 0.9rem 1.25rem; margin-bottom: 0.95rem; border-color: var(--ev-border-strong);
    }
    .timer-banner.timer-low { border-color: var(--ev-danger); background: var(--ev-danger-bg); }
    .timer-left { display: flex; align-items: baseline; gap: 0.9rem; flex-wrap: wrap; }
    .timer-kicker { font-size: 0.78rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--ev-muted); }
    .monitor-clock { font-family: var(--ev-font-mono); font-size: 2.15rem; font-weight: 700; letter-spacing: 0.05em; color: var(--ev-text); line-height: 1; }
    .timer-banner.timer-low .monitor-clock { color: var(--ev-danger); }
    .time-ctrl { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
    .time-in { width: 68px; padding: 0.36rem 0.5rem; font-size: 0.86rem; font-family: var(--ev-font-mono); font-weight: 600; }
    .min-unit { font-size: 0.8rem; color: var(--ev-muted); margin-right: 0.15rem; }
    .view-switch { display: flex; gap: 0.3rem; flex-wrap: wrap; }
    .stats-strip { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }
    .alert-chip { background: var(--ev-danger-bg); color: var(--ev-danger); border: 1px solid var(--ev-danger-border); }
    .offline-chip { background: var(--ev-hover); color: var(--ev-muted); border: 1px dashed var(--ev-border-strong); }
    .notice-bar {
      display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap;
      padding: 0.75rem 1rem; margin-bottom: 1rem; border-radius: 8px;
      background: var(--ev-accent-soft); border: 1px solid var(--ev-accent-border); font-size: 0.84rem;
    }
    .empty { text-align: center; padding: 2.5rem 1.5rem; }
    .mt { margin-top: 1rem; }
    .list-workspace { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 1rem; align-items: start; }
    .stations-list { display: flex; flex-direction: column; gap: 0.65rem; }
    .stations-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 0.8rem; }
    .station-card {
      width: 100%; text-align: left; cursor: pointer; font-family: inherit;
      display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap;
      transition: border-color 0.15s ease, transform 0.12s ease;
    }
    .station-card:hover { border-color: var(--ev-accent); }
    .card-info { min-width: 0; }
    .card-alert { border-color: var(--ev-danger); background: var(--ev-danger-bg); }
    .card-offline { border-style: dashed; border-color: #64748b; opacity: 0.82; }
    .card-done { opacity: 0.72; background: var(--ev-surface-alt); }
    .card-selected { box-shadow: 0 0 0 2px var(--ev-accent); border-color: var(--ev-accent); }
    .row-actions { display: flex; align-items: center; gap: 0.45rem; flex-wrap: wrap; }
    .side-insp { width: 330px; position: sticky; top: 74px; }
    @media (max-width: 1024px) {
      .list-workspace { grid-template-columns: 1fr; }
      .side-insp { width: 100%; position: static; }
    }
  `,
})
export class LiveMonitorComponent implements OnInit, OnDestroy {
  protected readonly sessionService = inject(ExamSessionService);
  protected readonly formatDuration = formatDuration;
  protected readonly viewMode = signal<MonitorViewMode>('map');
  protected readonly deltaMinutes = signal<number>(10);
  protected readonly selectedTokenId = signal<number | null>(null);
  private pollHandle: ReturnType<typeof setInterval> | null = null;

  protected readonly selectedStation = computed<StationSummary | null>(() => {
    const id = this.selectedTokenId();
    return id ? (this.sessionService.stations().find((s) => s.token_id === id) ?? null) : null;
  });

  protected readonly activeCount = computed(
    () => this.sessionService.stations().filter((s) => s.enabled_at && s.status !== 'finished' && s.status !== 'annulled').length
  );
  protected readonly pendingCount = computed(
    () => this.sessionService.stations().filter((s) => !s.enabled_at && s.status !== 'finished' && s.status !== 'annulled').length
  );
  protected readonly finishedCount = computed(
    () => this.sessionService.stations().filter((s) => s.status === 'finished' || s.has_evidence).length
  );
  protected readonly alertStationsCount = computed(
    () => this.sessionService.stations().filter((s) => (s.alert_count || 0) > 0).length
  );
  protected readonly offlineCount = computed(
    () =>
      this.sessionService
        .stations()
        .filter((s) => s.is_online === false && s.status !== 'finished' && !s.has_evidence && s.status !== 'annulled')
        .length
  );

  constructor() {
    effect(() => {
      const active = this.sessionService.activeSession();
      if (active) {
        this.sessionService.connectMonitorSocket(active.id);
      } else {
        this.sessionService.disconnectMonitorSocket();
      }
    });
  }

  ngOnInit(): void {
    this.sessionService.loadActiveSession();
    let ticks = 0;
    this.pollHandle = setInterval(() => {
      const active = this.sessionService.activeSession();
      if (!active) return;
      ticks += 1;
      if (!this.sessionService.wsConnected() || ticks % 5 === 0) {
        this.sessionService.loadStations(active.id);
      }
    }, 3000);
  }

  ngOnDestroy(): void {
    if (this.pollHandle) clearInterval(this.pollHandle);
    this.sessionService.disconnectMonitorSocket();
  }

  protected applyGlobalTime(sessionId: number, sign: 1 | -1): void {
    const mins = Math.max(1, Math.abs(Math.floor(this.deltaMinutes() || 0)));
    this.sessionService.adjustSessionTime(sessionId, sign * mins);
  }

  protected vlsmContentFor(groupName: string): string {
    const groups = this.sessionService.activeSession()?.vlsm_groups ?? [];
    return groups.find((g) => g.name === groupName)?.content ?? '';
  }
}
