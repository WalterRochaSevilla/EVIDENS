import { Component, inject } from '@angular/core';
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
          <p class="muted">{{ session.name }} · Token general: <strong>{{ session.generalToken }}</strong></p>
        </div>
        <span class="ev-badge ev-badge-ok">● Esperando estaciones</span>
      </section>

      <div class="ev-card empty">
        <p><strong>Ninguna estación conectada aún.</strong></p>
        <p class="muted">
          A medida que los estudiantes ingresen el token <strong>{{ session.generalToken }}</strong>
          y su nombre, aparecerán aquí con su grupo VLSM asignado para que usted los habilite.
        </p>
      </div>
    } @else {
      <section class="head">
        <div>
          <h1>Monitor en Vivo</h1>
          <p class="muted">Supervisión de estaciones durante la evaluación práctica.</p>
        </div>
      </section>

      <div class="ev-card empty">
        <p><strong>No hay ninguna sesión de examen activa.</strong></p>
        <p class="muted">Inicie una sesión para habilitar estaciones y supervisar el aula.</p>
        <a routerLink="/sesiones" class="ev-btn ev-btn-primary mt">Crear sesión</a>
      </div>
    }
  `,
  styles: `
    .head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1.25rem; }
    h1 { margin: 0; font-size: 1.45rem; }
    .muted { margin: 0.3rem 0 0; color: var(--ev-muted); font-size: 0.88rem; }
    .empty { text-align: center; padding: 2.75rem 1.5rem; }
    .mt { margin-top: 1rem; }
  `,
})
export class LiveMonitorComponent {
  protected readonly sessionService = inject(ExamSessionService);
}
