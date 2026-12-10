import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ExamSessionService } from '../../core/services/exam-session.service';
import { CreateSessionFormComponent } from './create-session-form.component';

@Component({
  selector: 'app-exam-dashboard',
  imports: [RouterLink, CreateSessionFormComponent],
  template: `
    @if (sessionService.activeSession(); as session) {
      <section class="page-head">
        <div>
          <span class="ev-badge ev-badge-ok">● Sesión activa</span>
          <h1>{{ session.name }}</h1>
          <p class="subtitle">Iniciada: {{ session.createdAt }} · Duración: {{ session.durationMinutes }} min</p>
        </div>
        <div class="actions">
          <a routerLink="/monitor" class="ev-btn ev-btn-primary">Abrir Monitor en Vivo</a>
          <button type="button" class="ev-btn ev-btn-danger" (click)="sessionService.finishActiveSession()">
            Finalizar sesión
          </button>
        </div>
      </section>

      <div class="summary-grid">
        <article class="ev-card token-card">
          <span class="label">Token general del aula</span>
          <strong class="big-token">{{ session.generalToken }}</strong>
          <p class="muted">Proyecte este código para que los estudiantes ingresen junto con su nombre.</p>
        </article>

        <article class="ev-card">
          <span class="label">Recursos configurados</span>
          <ul class="meta-list">
            <li><strong>Grupos VLSM:</strong> {{ session.vlsmGroups.length }} cargados</li>
            <li>
              <strong>Instrucciones:</strong>
              {{ session.instructionsFileName || 'Sin documento cargado' }}
            </li>
            <li>
              <strong>Topología (.pkt):</strong>
              {{ session.usesDefaultTopology ? 'Topología base vacía' : session.topologyFileName }}
            </li>
          </ul>
        </article>
      </div>

      <section class="ev-card">
        <h2>Distribución de grupos VLSM</h2>
        <div class="groups-grid">
          @for (group of session.vlsmGroups; track group.name) {
            <article class="group-item">
              <div class="group-title">
                <strong>{{ group.name }}</strong>
                <span class="ev-badge ev-badge-neutral">{{ group.students.length }} est.</span>
              </div>
              @if (group.students.length > 0) {
                <ul class="students">
                  @for (st of group.students; track st) {
                    <li>{{ st }}</li>
                  }
                </ul>
              } @else {
                <p class="muted">Asignación automática al conectarse</p>
              }
            </article>
          }
        </div>
      </section>
    } @else {
      <section class="page-head">
        <div>
          <h1>Nueva Sesión de Examen</h1>
          <p class="subtitle">No hay ninguna sesión en curso. Configure los archivos y parámetros para iniciar.</p>
        </div>
      </section>
      <app-create-session-form />
    }
  `,
  styles: `
    .page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1.35rem; }
    h1 { margin: 0.35rem 0 0; font-size: 1.45rem; }
    h2 { margin: 0 0 1rem; font-size: 1rem; }
    .subtitle { margin: 0.25rem 0 0; color: var(--ev-muted); font-size: 0.88rem; }
    .actions { display: flex; gap: 0.6rem; flex-wrap: wrap; }
    .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; margin-bottom: 1.15rem; }
    .label { font-size: 0.78rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--ev-muted); }
    .token-card { border-color: var(--ev-accent-border); background: var(--ev-accent-soft); }
    .big-token { display: block; font-family: Consolas, monospace; font-size: 2rem; letter-spacing: 0.1em; color: var(--ev-accent); margin: 0.35rem 0; }
    .muted { margin: 0; font-size: 0.82rem; color: var(--ev-muted); }
    .meta-list { margin: 0.6rem 0 0; padding-left: 1.1rem; font-size: 0.88rem; display: flex; flex-direction: column; gap: 0.35rem; }
    .groups-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 0.85rem; }
    .group-item { border: 1px solid var(--ev-border); border-radius: 8px; padding: 0.8rem; background: #fafafa; }
    .group-title { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.45rem; font-size: 0.88rem; }
    .students { margin: 0; padding-left: 1.1rem; font-size: 0.82rem; display: flex; flex-direction: column; gap: 0.15rem; }
  `,
})
export class ExamDashboardComponent {
  protected readonly sessionService = inject(ExamSessionService);
}
