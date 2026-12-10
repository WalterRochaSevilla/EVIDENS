import { Component, OnDestroy, OnInit, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ExamSessionService } from '../../core/services/exam-session.service';

@Component({
  selector: 'app-live-monitor',
  imports: [RouterLink],
  template: `
    @if (sessionService.activeSession(); as session) {
      <section class="head">
        <div>
          <h1>Monitor en Vivo</h1>
          <p class="muted">{{ session.name }} · Token general: <strong>{{ session.general_token }}</strong></p>
        </div>
        <button type="button" class="ev-btn ev-btn-ghost" (click)="sessionService.loadStations(session.id)">
          Actualizar estaciones
        </button>
      </section>

      @if (sessionService.stations().length === 0) {
        <div class="ev-card empty">
          <p><strong>Ninguna estación conectada aún.</strong></p>
          <p class="muted">
            Cuando un estudiante ingrese el token <strong>{{ session.general_token }}</strong>
            y su nombre desde el cliente portable, aparecerá aquí para que valide su VLSM y lo habilite.
          </p>
        </div>
      } @else {
        <div class="stations-list">
          @for (st of sessionService.stations(); track st.token_id) {
            <article class="ev-card station-row">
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
                    class="ev-btn ev-btn-primary btn-sm"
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
      <section class="head">
        <div>
          <h1>Monitor en Vivo</h1>
          <p class="muted">Supervisión de estaciones durante la evaluación práctica.</p>
        </div>
      </section>
      <div class="ev-card empty">
        <p><strong>No hay ninguna sesión de examen activa.</strong></p>
        <a routerLink="/sesiones" class="ev-btn ev-btn-primary mt">Crear sesión</a>
      </div>
    }
  `,
  styles: `
    .head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1.25rem; }
    h1 { margin: 0; font-size: 1.45rem; }
    .muted { margin: 0.3rem 0 0; color: var(--ev-muted); font-size: 0.86rem; }
    .empty { text-align: center; padding: 2.75rem 1.5rem; }
    .mt { margin-top: 1rem; }
    .stations-list { display: flex; flex-direction: column; gap: 0.75rem; }
    .station-row { display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; }
    .row-actions { display: flex; align-items: center; gap: 0.65rem; }
    .btn-sm { padding: 0.4rem 0.85rem; font-size: 0.82rem; }
  `,
})
export class LiveMonitorComponent implements OnInit, OnDestroy {
  protected readonly sessionService = inject(ExamSessionService);
  private pollHandle: ReturnType<typeof setInterval> | null = null;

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
