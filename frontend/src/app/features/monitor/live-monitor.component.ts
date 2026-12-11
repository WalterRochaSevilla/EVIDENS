import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ExamSessionService } from '../../core/services/exam-session.service';
import { LabMapComponent } from './lab-map.component';

type MonitorViewMode = 'map' | 'grid' | 'list';

@Component({
  selector: 'app-live-monitor',
  imports: [RouterLink, LabMapComponent],
  template: `
    <section class="head">
      <div>
        <h1>Monitor en Vivo</h1>
        @if (sessionService.activeSession(); as session) {
          <p class="muted">
            {{ session.name }} · Token general: <strong class="mono">{{ session.general_token }}</strong>
          </p>
        } @else {
          <p class="muted">Supervisión de estaciones y plano del laboratorio de Redes de Computadoras I.</p>
        }
      </div>

      <div class="head-controls">
        <div class="view-switch" role="group" aria-label="Modo de visualización">
          <button
            type="button"
            class="ev-btn ev-btn-sm"
            [class.ev-btn-primary]="viewMode() === 'map'"
            [class.ev-btn-ghost]="viewMode() !== 'map'"
            (click)="viewMode.set('map')"
          >
            Ver mapa
          </button>
          <button
            type="button"
            class="ev-btn ev-btn-sm"
            [class.ev-btn-primary]="viewMode() === 'grid'"
            [class.ev-btn-ghost]="viewMode() !== 'grid'"
            (click)="viewMode.set('grid')"
          >
            Cuadrícula
          </button>
          <button
            type="button"
            class="ev-btn ev-btn-sm"
            [class.ev-btn-primary]="viewMode() === 'list'"
            [class.ev-btn-ghost]="viewMode() !== 'list'"
            (click)="viewMode.set('list')"
          >
            Lista
          </button>
        </div>

        @if (sessionService.activeSession(); as session) {
          <button
            type="button"
            class="ev-btn ev-btn-ghost ev-btn-sm"
            (click)="sessionService.loadStations(session.id)"
          >
            Actualizar
          </button>
        }
      </div>
    </section>

    @if (sessionService.activeSession(); as session) {
      <div class="stats-strip">
        <span class="ev-badge ev-badge-neutral">Conectadas: {{ sessionService.stations().length }}</span>
        <span class="ev-badge ev-badge-warn">Esperando VLSM: {{ pendingCount() }}</span>
        <span class="ev-badge ev-badge-ok">Habilitadas: {{ enabledCount() }}</span>
      </div>

      @if (viewMode() === 'map') {
        <app-lab-map
          [stations]="sessionService.stations()"
          (enableRequested)="sessionService.enableStation($event)"
        />
      } @else if (sessionService.stations().length === 0) {
        <div class="ev-card empty">
          <p><strong>Ninguna estación conectada aún.</strong></p>
          <p class="muted">
            Cuando un estudiante ingrese el token <strong class="mono">{{ session.general_token }}</strong>
            y su nombre desde el cliente portable, aparecerá aquí para validar su VLSM y habilitarlo.
          </p>
        </div>
      } @else {
        <div [class]="viewMode() === 'grid' ? 'stations-grid' : 'stations-list'">
          @for (st of sessionService.stations(); track st.token_id) {
            <article class="ev-card station-card">
              <div>
                <strong>{{ st.student_name }}</strong>
                <p class="muted">{{ st.vlsm_group }} · MAC: {{ st.station_mac || 'Sin MAC' }}</p>
              </div>
              <div class="row-actions">
                @if (st.enabled_at) {
                  <span class="ev-badge ev-badge-ok">● Habilitado</span>
                } @else {
                  <span class="ev-badge ev-badge-warn">Esperando VLSM</span>
                  <button
                    type="button"
                    class="ev-btn ev-btn-primary ev-btn-sm"
                    (click)="sessionService.enableStation(st.token_id)"
                  >
                    Habilitar estación
                  </button>
                }
              </div>
            </article>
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
          <p class="muted">Cree una sesión o seleccione «Ver mapa» para visualizar la distribución física del laboratorio.</p>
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
    .head-controls { display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }
    .view-switch { display: flex; gap: 0.3rem; flex-wrap: wrap; }
    .stats-strip { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }
    .notice-bar {
      display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap;
      padding: 0.75rem 1rem; margin-bottom: 1rem; border-radius: 8px;
      background: var(--ev-accent-soft); border: 1px solid var(--ev-accent-border); font-size: 0.84rem;
    }
    .empty { text-align: center; padding: 2.5rem 1.5rem; }
    .mt { margin-top: 1rem; }
    .stations-list { display: flex; flex-direction: column; gap: 0.7rem; }
    .stations-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 0.85rem; }
    .station-card { display: flex; justify-content: space-between; align-items: center; gap: 0.85rem; flex-wrap: wrap; }
    .row-actions { display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }
  `,
})
export class LiveMonitorComponent implements OnInit, OnDestroy {
  protected readonly sessionService = inject(ExamSessionService);
  protected readonly viewMode = signal<MonitorViewMode>('map');
  private pollHandle: ReturnType<typeof setInterval> | null = null;

  protected readonly enabledCount = computed(
    () => this.sessionService.stations().filter((s) => s.enabled_at !== null).length
  );
  protected readonly pendingCount = computed(
    () => this.sessionService.stations().filter((s) => s.enabled_at === null).length
  );

  ngOnInit(): void {
    this.sessionService.loadActiveSession();
    this.pollHandle = setInterval(() => {
      const active = this.sessionService.activeSession();
      if (active) {
        this.sessionService.loadStations(active.id);
      }
    }, 5000);
  }

  ngOnDestroy(): void {
    if (this.pollHandle) {
      clearInterval(this.pollHandle);
    }
  }
}
