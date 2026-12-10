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
            <span>Redes de Computadoras I · UCB</span>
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

          @if (auth.isAuthenticated()) {
            <a routerLink="/sesiones" class="ev-btn ev-btn-primary ev-btn-sm">Ir al Panel</a>
          } @else {
            <a routerLink="/login" class="ev-btn ev-btn-primary ev-btn-sm">Acceso Docente</a>
          }
        </div>
      </header>

      <main class="hero-wrap">
        <section class="hero">
          <span class="ev-badge ev-badge-ok">Universidad Católica Boliviana · Regional Cochabamba</span>
          <h1>Gestión y Recopilación de Evidencias para Exámenes Prácticos</h1>
          <p class="lead">
            Plataforma dedicada a las evaluaciones prácticas de laboratorio en
            <strong>Redes de Computadoras I</strong>. Organiza sesiones, valida asignaciones VLSM y
            centraliza las entregas con integridad verificable.
          </p>
          <div class="cta-row">
            <a
              [routerLink]="auth.isAuthenticated() ? '/sesiones' : '/login'"
              class="ev-btn ev-btn-primary cta-main"
            >
              {{ auth.isAuthenticated() ? 'Abrir Panel Docente' : 'Ingresar como Docente' }}
            </a>
          </div>
        </section>

        <section class="pillars" aria-label="Flujo de evaluación">
          <article class="ev-card pillar">
            <span class="step-num">01</span>
            <h2>Configuración de Sesión</h2>
            <p>Defina la evaluación, cargue los grupos VLSM, sortee estudiantes y genere el código de aula.</p>
          </article>
          <article class="ev-card pillar">
            <span class="step-num">02</span>
            <h2>Validación y Supervisión</h2>
            <p>Verifique el cálculo VLSM de cada estudiante y habilite su estación desde el monitor en vivo.</p>
          </article>
          <article class="ev-card pillar">
            <span class="step-num">03</span>
            <h2>Evidencias Verificables</h2>
            <p>Revise comandos Cisco IOS, archivos .pkt e incidentes consolidados en paquetes firmados SHA-256.</p>
          </article>
        </section>
      </main>

      <footer class="foot">
        <span>EVIDENS · Ingeniería de Sistemas — UCB Regional Cochabamba</span>
      </footer>
    </div>
  `,
  styles: `
    .landing { min-height: 100vh; display: flex; flex-direction: column; background: var(--ev-bg); }
    .top-bar {
      display: flex; justify-content: space-between; align-items: center; gap: 1rem;
      padding: 0.9rem 1.75rem; background: var(--ev-surface);
      border-bottom: 1px solid var(--ev-border); flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 0.7rem; }
    .brand-logo { width: 34px; height: 34px; border-radius: 8px; object-fit: contain; }
    .brand strong { display: block; font-size: 1rem; letter-spacing: 0.04em; color: var(--ev-text); }
    .brand span { display: block; font-size: 0.74rem; color: var(--ev-muted); }
    .top-actions { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
    .hero-wrap { flex: 1; max-width: 1040px; width: 100%; margin: 0 auto; padding: 3.5rem 1.5rem 2.5rem; }
    .hero { text-align: center; max-width: 720px; margin: 0 auto 3rem; }
    .hero h1 { margin: 1rem 0 0.85rem; font-size: clamp(1.7rem, 3.6vw, 2.35rem); line-height: 1.2; }
    .lead { margin: 0; font-size: 1rem; line-height: 1.6; color: var(--ev-muted); }
    .cta-row { margin-top: 1.75rem; display: flex; justify-content: center; }
    .cta-main { padding: 0.72rem 1.5rem; font-size: 0.95rem; }
    .pillars { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; }
    .pillar { display: flex; flex-direction: column; gap: 0.45rem; }
    .step-num { font-family: Consolas, monospace; font-size: 0.8rem; font-weight: 700; color: var(--ev-accent); }
    .pillar h2 { margin: 0; font-size: 1rem; }
    .pillar p { margin: 0; font-size: 0.86rem; line-height: 1.5; color: var(--ev-muted); }
    .foot {
      text-align: center; padding: 1.15rem; font-size: 0.78rem;
      color: var(--ev-muted); border-top: 1px solid var(--ev-border); background: var(--ev-surface);
    }
  `,
})
export class LandingComponent {
  protected readonly auth = inject(AuthService);
  protected readonly theme = inject(ThemeService);
}
