import { Component, OnInit, inject } from '@angular/core';

import { ExamSessionService } from '../../core/services/exam-session.service';

@Component({
  selector: 'app-evidence-viewer',
  template: `
    <section class="head">
      <div>
        <h1>Evidencias</h1>
        <p class="muted">Paquetes entregados organizados por sesión de examen y estudiante.</p>
      </div>
    </section>

    @if (sessionService.finishedSessions().length === 0) {
      <div class="ev-card empty">
        <p><strong>No hay evidencias registradas todavía.</strong></p>
        <p class="muted">
          Cuando finalice una sesión de examen, sus entregas aparecerán agrupadas por el nombre de la sesión.
        </p>
      </div>
    } @else {
      <div class="sessions-list">
        @for (session of sessionService.finishedSessions(); track session.id) {
          <article class="ev-card session-row">
            <div>
              <strong>{{ session.name }}</strong>
              <p class="muted">{{ session.vlsm_groups.length }} grupos VLSM · Token: {{ session.general_token }}</p>
            </div>
            <span class="ev-badge ev-badge-neutral">Sin paquetes aún</span>
          </article>
        }
      </div>
    }
  `,
  styles: `
    .head { margin-bottom: 1.25rem; }
    h1 { margin: 0; font-size: 1.45rem; }
    .muted { margin: 0.25rem 0 0; color: var(--ev-muted); font-size: 0.88rem; }
    .empty { text-align: center; padding: 2.75rem 1.5rem; }
    .sessions-list { display: flex; flex-direction: column; gap: 0.75rem; }
    .session-row { display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
  `,
})
export class EvidenceViewerComponent implements OnInit {
  protected readonly sessionService = inject(ExamSessionService);

  ngOnInit(): void {
    this.sessionService.loadFinishedSessions();
  }
}
