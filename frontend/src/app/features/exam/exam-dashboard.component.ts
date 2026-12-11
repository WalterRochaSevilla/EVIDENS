import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { StationSummary } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';
import { formatDuration } from '../../core/services/vlsm-parser';
import { CreateSessionFormComponent } from './create-session-form.component';

@Component({
  selector: 'app-exam-dashboard',
  imports: [FormsModule, RouterLink, CreateSessionFormComponent],
  template: `
    @if (sessionService.activeSession(); as session) {
      <section class="page-head">
        <div>
          <span class="ev-badge ev-badge-ok">● Sesión activa</span>
          <h1>{{ session.name }}</h1>
          <p class="subtitle">
            Duración configurada: {{ formatDuration(session.duration_minutes) }} · Estaciones conectadas: {{ sessionService.stations().length }}
          </p>
        </div>
        <div class="actions">
          <a routerLink="/monitor" class="ev-btn ev-btn-primary">Abrir Monitor en Vivo</a>
          <button
            type="button"
            class="ev-btn ev-btn-danger"
            [disabled]="sessionService.busy()"
            (click)="sessionService.finishActiveSession()"
          >
            Finalizar sesión
          </button>
        </div>
      </section>

      <div class="summary-grid">
        <article class="ev-card timer-card" [class.timer-low]="sessionService.remainingSeconds() <= 300">
          <span class="label">Tiempo restante global del aula</span>
          <strong class="big-timer">{{ sessionService.formattedCountdown() }}</strong>
          <div class="time-bar">
            <input
              class="ev-input time-input"
              type="number"
              min="1"
              max="120"
              name="sessionDeltaMin"
              [ngModel]="deltaMinutes()"
              (ngModelChange)="deltaMinutes.set(+$event || 5)"
              aria-label="Minutos a ajustar"
            />
            <span class="min-unit">min</span>
            <button type="button" class="ev-btn ev-btn-primary ev-btn-sm" (click)="applyTime(session.id, 1)">
              + Aumentar
            </button>
            <button type="button" class="ev-btn ev-btn-danger ev-btn-sm" (click)="applyTime(session.id, -1)">
              − Reducir
            </button>
          </div>
        </article>

        <article class="ev-card token-card">
          <span class="label">Token general del aula</span>
          <strong class="big-token">{{ session.general_token }}</strong>
          <p class="muted">Proyecte este código para que los estudiantes ingresen junto con sus apellidos y nombres.</p>
        </article>

        <article class="ev-card">
          <span class="label">Recursos configurados</span>
          <ul class="meta-list">
            <li><strong>Grupos VLSM:</strong> {{ session.vlsm_groups.length }} cargados</li>
            <li><strong>Instrucciones:</strong> {{ session.instructions_file_name || 'Sin documento cargado' }}</li>
            <li>
              <strong>Topología (.pkt):</strong>
              {{ session.uses_default_topology ? 'Topología base vacía' : session.topology_file_name }}
            </li>
            <li>
              <strong>Bloqueos activos:</strong>
              {{ session.blocked_domains?.length || 0 }} dominios · {{ session.monitored_keywords?.length || 0 }} alertas
            </li>
          </ul>
        </article>
      </div>

      <section class="ev-card">
        <h2>Distribución de grupos VLSM</h2>
        <div class="groups-grid">
          @for (group of liveGroups(); track group.name) {
            <article class="group-item">
              <div class="group-title">
                <strong>{{ group.name }}</strong>
                <span class="ev-badge ev-badge-neutral">{{ group.totalCount }} est.</span>
              </div>
              @if (group.connected.length > 0) {
                <ul class="students">
                  @for (st of group.connected; track st.token_id) {
                    <li class="live-st">
                      <span>{{ st.student_name }}</span>
                      @if ((st.alert_count || 0) > 0) {
                        <span class="mini-tag danger">⚠ {{ st.alert_count }}</span>
                      } @else if (st.status === 'finished' || st.has_evidence) {
                        <span class="mini-tag done">Entregado</span>
                      } @else if (st.enabled_at) {
                        <span class="mini-tag ok">Activo</span>
                      } @else {
                        <span class="mini-tag warn">VLSM</span>
                      }
                    </li>
                  }
                </ul>
              }
              @if (group.pendingRoster.length > 0) {
                <ul class="students roster-pending">
                  @for (name of group.pendingRoster; track name) {
                    <li class="live-st">
                      <span>{{ name }}</span>
                      <span class="mini-tag done">Sorteado</span>
                    </li>
                  }
                </ul>
              }
              @if (group.totalCount === 0) {
                <p class="muted">Sin estudiantes sorteados aún</p>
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
      @if (sessionService.error()) {
        <p class="err-box">{{ sessionService.error() }}</p>
      }
      <app-create-session-form />
    }
  `,
  styles: `
    .page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1.25rem; flex-wrap: wrap; }
    h1 { margin: 0.35rem 0 0; font-size: 1.45rem; }
    h2 { margin: 0 0 1rem; font-size: 1rem; }
    .subtitle { margin: 0.25rem 0 0; color: var(--ev-muted); font-size: 0.88rem; }
    .actions { display: flex; gap: 0.6rem; flex-wrap: wrap; }
    .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem; margin-bottom: 1.15rem; }
    .label { font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--ev-muted); }
    .timer-card { border-color: var(--ev-border-strong); display: flex; flex-direction: column; justify-content: space-between; }
    .timer-card.timer-low { border-color: var(--ev-danger); background: var(--ev-danger-bg); }
    .big-timer {
      display: block; font-family: var(--ev-font-mono); font-size: 2.55rem; font-weight: 700;
      letter-spacing: 0.05em; color: var(--ev-text); margin: 0.3rem 0 0.65rem; line-height: 1.1;
    }
    .timer-card.timer-low .big-timer { color: var(--ev-danger); }
    .token-card { border-color: var(--ev-accent-border); background: var(--ev-accent-soft); }
    .big-token { display: block; font-family: var(--ev-font-mono); font-size: 2rem; letter-spacing: 0.08em; color: var(--ev-accent); margin: 0.35rem 0; word-break: break-all; }
    .muted { margin: 0; font-size: 0.82rem; color: var(--ev-muted); }
    .meta-list { margin: 0.55rem 0 0; padding-left: 1.1rem; font-size: 0.84rem; display: flex; flex-direction: column; gap: 0.32rem; }
    .time-bar { display: flex; align-items: center; gap: 0.45rem; flex-wrap: wrap; }
    .time-input { width: 68px; padding: 0.38rem 0.5rem; font-size: 0.86rem; font-family: var(--ev-font-mono); font-weight: 600; }
    .min-unit { font-size: 0.8rem; color: var(--ev-muted); margin-right: 0.15rem; }
    .groups-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.85rem; }
    .group-item { border: 1px solid var(--ev-border); border-radius: 8px; padding: 0.85rem; background: var(--ev-surface-alt); }
    .group-title { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.55rem; font-size: 0.88rem; }
    .students { margin: 0; padding: 0; list-style: none; font-size: 0.82rem; display: flex; flex-direction: column; gap: 0.32rem; }
    .live-st { display: flex; justify-content: space-between; align-items: center; gap: 0.4rem; }
    .roster-pending { margin-top: 0.35rem; }
    .mini-tag { font-size: 0.68rem; font-weight: 700; padding: 0.12rem 0.42rem; border-radius: 4px; flex-shrink: 0; }
    .mini-tag.ok { background: var(--ev-accent-soft); color: var(--ev-accent); }
    .mini-tag.warn { background: var(--ev-warn-bg); color: var(--ev-warn); }
    .mini-tag.danger { background: var(--ev-danger-bg); color: var(--ev-danger); }
    .mini-tag.done { background: var(--ev-hover); color: var(--ev-muted); }
    .err-box { margin: 0 0 1rem; padding: 0.7rem 0.9rem; border-radius: 8px; background: var(--ev-danger-bg); color: var(--ev-danger); font-size: 0.86rem; }
  `,
})
export class ExamDashboardComponent implements OnInit, OnDestroy {
  protected readonly sessionService = inject(ExamSessionService);
  protected readonly formatDuration = formatDuration;
  protected readonly deltaMinutes = signal<number>(10);
  private pollHandle: ReturnType<typeof setInterval> | null = null;

  protected readonly liveGroups = computed(() => {
    const session = this.sessionService.activeSession();
    const stations = this.sessionService.stations();
    if (!session) return [];

    return session.vlsm_groups.map((group) => {
      const connected: StationSummary[] = stations.filter((s) => s.vlsm_group === group.name);
      const connectedNorm = connected.map((s) => this.normalize(s.student_name));
      const pendingRoster = group.students.filter((rosterName) => {
        const words = this.normalize(rosterName).split(/\s+/).filter(Boolean);
        return !connectedNorm.some((cn) => words.every((w) => cn.includes(w)));
      });
      return {
        name: group.name,
        connected,
        pendingRoster,
        totalCount: connected.length + pendingRoster.length,
      };
    });
  });

  ngOnInit(): void {
    this.sessionService.loadActiveSession();
    this.pollHandle = setInterval(() => {
      const active = this.sessionService.activeSession();
      if (active) this.sessionService.loadStations(active.id);
    }, 5000);
  }

  ngOnDestroy(): void {
    if (this.pollHandle) clearInterval(this.pollHandle);
  }

  protected applyTime(sessionId: number, sign: 1 | -1): void {
    const mins = Math.max(1, Math.abs(Math.floor(this.deltaMinutes() || 0)));
    this.sessionService.adjustSessionTime(sessionId, sign * mins);
  }

  private normalize(text: string): string {
    return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  }
}
