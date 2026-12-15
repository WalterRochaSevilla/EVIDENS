import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../core/services/auth.service';
import { ThemeService } from '../../core/services/theme.service';

@Component({
  selector: 'app-landing',
  imports: [RouterLink],
  template: `
    <div class="landing">
      <header class="top-bar">
        <div class="brand">
          <img src="evidens-logo.png" alt="Logo EVIDENS" class="brand-logo" />
          <div>
            <strong>EVIDENS</strong>
            <span>Universidad Católica Boliviana · Regional Cochabamba</span>
          </div>
        </div>

        <div class="top-actions">
          <button
            type="button"
            class="ev-btn ev-btn-ghost ev-btn-sm"
            (click)="theme.toggle()"
            [attr.aria-label]="theme.isDark() ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro'"
          >
            {{ theme.isDark() ? '☀ Modo claro' : '☾ Modo oscuro' }}
          </button>

          <a
            [routerLink]="auth.isAuthenticated() ? '/sesiones' : '/login'"
            class="ev-btn ev-btn-primary ev-btn-sm"
          >
            {{ auth.isAuthenticated() ? 'Ir al Panel' : 'Acceso Docente' }}
          </a>
        </div>
      </header>

      <main class="main-wrap">
        <section class="intro">
          <p class="kicker">Ingeniería de Sistemas · Redes de Computadoras I</p>
          <h1>Sistema de Evidencias para Exámenes Prácticos de Laboratorio</h1>
          <p class="lead">
            Administra sesiones de evaluación en Cisco Packet Tracer, distribuye esquemas VLSM
            por grupos y consolida la evidencia técnica de cada estación con integridad verificable.
          </p>
          <div class="cta-row">
            <a
              [routerLink]="auth.isAuthenticated() ? '/sesiones' : '/login'"
              class="ev-btn ev-btn-primary cta-main"
            >
              {{ auth.isAuthenticated() ? 'Abrir Panel Docente' : 'Ingresar como Docente' }}
            </a>
            <div class="portable-cta">
              <a
                [href]="portableDownloadUrl"
                class="ev-btn ev-btn-ghost cta-main portable-btn"
                rel="noopener noreferrer"
                download
              >
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="7 10 12 15 17 10" />
                  <line x1="12" y1="15" x2="12" y2="3" />
                </svg>
                <span>Descargar Cliente Portable (.exe)</span>
              </a>
              <span class="portable-sub">Solo para estaciones de estudiantes · Windows</span>
            </div>
          </div>
        </section>

        <aside class="ev-card summary-box" aria-label="Alcance del sistema">
          <h2>Flujo de evaluación en laboratorio</h2>
          <dl class="flow-list">
            <div class="flow-item">
              <dt>Preparación de sesión</dt>
              <dd>Definición de parcial, recuperatorio o final, carga de grupos VLSM, sorteo y token único del aula.</dd>
            </div>
            <div class="flow-item">
              <dt>Habilitación individual</dt>
              <dd>Control en vivo de estaciones conectadas y habilitación tras la revisión manual del cálculo VLSM.</dd>
            </div>
            <div class="flow-item">
              <dt>Paquete verificable</dt>
              <dd>Recopilación de comandos IOS, archivo .pkt, incidentes y firma criptográfica SHA-256 por estudiante.</dd>
            </div>
          </dl>
        </aside>
      </main>

      <footer class="foot">
        <span>EVIDENS · Asignatura Redes de Computadoras I — UCB Regional Cochabamba</span>
      </footer>
    </div>
  `,
  styles: `
    .landing { min-height: 100vh; display: flex; flex-direction: column; background: var(--ev-bg); }
    .top-bar {
      display: flex; justify-content: space-between; align-items: center; gap: 1rem;
      padding: 0.85rem 2rem; background: var(--ev-surface);
      border-bottom: 1px solid var(--ev-border); flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 0.7rem; }
    .brand-logo { width: 34px; height: 34px; border-radius: 7px; object-fit: contain; }
    .brand strong { display: block; font-size: 0.98rem; letter-spacing: 0.04em; color: var(--ev-text); }
    .brand span { display: block; font-size: 0.75rem; color: var(--ev-muted); }
    .top-actions { display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }
    .main-wrap {
      flex: 1; max-width: 1220px; width: 100%; margin: 0 auto;
      padding: 4rem 2rem 3rem;
      display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(320px, 0.95fr);
      gap: 2.5rem; align-items: center;
    }
    .kicker {
      margin: 0 0 0.75rem; font-size: 0.8rem; font-weight: 700;
      text-transform: uppercase; letter-spacing: 0.07em; color: var(--ev-accent);
    }
    .intro h1 {
      margin: 0 0 1rem; font-size: clamp(1.85rem, 3.2vw, 2.55rem);
      line-height: 1.16; font-weight: 700;
    }
    .lead { margin: 0; font-size: 1rem; line-height: 1.6; color: var(--ev-muted); max-width: 56ch; }
    .cta-row {
      margin-top: 1.75rem; display: flex; align-items: flex-start;
      gap: 0.9rem; flex-wrap: wrap;
    }
    .cta-main { padding: 0.7rem 1.45rem; font-size: 0.93rem; }
    .portable-cta { display: flex; flex-direction: column; gap: 0.35rem; }
    .portable-btn { border-color: var(--ev-accent-border); color: var(--ev-accent); }
    .portable-btn:hover { background: var(--ev-accent-soft); border-color: var(--ev-accent); }
    .portable-sub { font-size: 0.76rem; color: var(--ev-muted); padding-left: 0.15rem; }
    .summary-box { padding: 1.5rem; border-top: 3px solid var(--ev-accent); }
    .summary-box h2 { margin: 0 0 1.1rem; font-size: 1rem; }
    .flow-list { margin: 0; display: flex; flex-direction: column; gap: 1rem; }
    .flow-item { padding-top: 0.9rem; border-top: 1px solid var(--ev-border); }
    .flow-item:first-child { padding-top: 0; border-top: none; }
    .flow-item dt { font-size: 0.88rem; font-weight: 700; color: var(--ev-text); margin-bottom: 0.2rem; }
    .flow-item dd { margin: 0; font-size: 0.84rem; line-height: 1.5; color: var(--ev-muted); }
    .foot {
      text-align: center; padding: 1rem 1.5rem; font-size: 0.78rem;
      color: var(--ev-muted); border-top: 1px solid var(--ev-border); background: var(--ev-surface);
    }
    @media (max-width: 860px) {
      .main-wrap { grid-template-columns: 1fr; padding: 2.25rem 1.25rem; gap: 1.5rem; }
      .top-bar { padding: 0.8rem 1.25rem; }
    }
  `,
})
export class LandingComponent {
  protected readonly portableDownloadUrl =
    'https://github.com/WalterRochaSevilla/EVIDENS/releases/latest/download/EVIDENS_Cliente.exe';
  protected readonly auth = inject(AuthService);
  protected readonly theme = inject(ThemeService);
}
