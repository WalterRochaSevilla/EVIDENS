import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../../core/services/auth.service';
import { ThemeService } from '../../core/services/theme.service';

@Component({
  selector: 'app-login',
  imports: [FormsModule, RouterLink],
  template: `
    <div class="login-page">
      <div class="login-topbar">
        <a routerLink="/" class="ev-btn ev-btn-ghost ev-btn-sm">← Volver al inicio</a>
        <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm" (click)="theme.toggle()">
          {{ theme.isDark() ? '☀ Modo claro' : '☾ Modo oscuro' }}
        </button>
      </div>

      <div class="login-center">
        <form class="ev-card login-card" (ngSubmit)="onSubmit()">
          <div class="login-head">
            <img src="evidens-logo.png" alt="Logo EVIDENS" class="logo" />
            <div>
              <h1>Acceso Docente</h1>
              <p class="muted">EVIDENS · Redes de Computadoras I (UCB)</p>
            </div>
          </div>

          <label class="field">
            <span>Correo institucional</span>
            <input
              class="ev-input"
              type="email"
              name="email"
              autocomplete="username"
              [ngModel]="email()"
              (ngModelChange)="email.set($event)"
              placeholder="docente@ucb.edu.bo"
              required
            />
          </label>

          <div class="field">
            <label for="login-pass">Contraseña</label>
            <div class="pass-wrap">
              <input
                id="login-pass"
                class="ev-input pass-input"
                [type]="showPassword() ? 'text' : 'password'"
                name="password"
                autocomplete="current-password"
                [ngModel]="password()"
                (ngModelChange)="password.set($event)"
                placeholder="Ingrese su contraseña"
                required
              />
              <button
                type="button"
                class="ev-btn ev-btn-ghost pass-toggle"
                (click)="togglePassword()"
                [attr.aria-label]="showPassword() ? 'Ocultar contraseña' : 'Mostrar contraseña'"
                [title]="showPassword() ? 'Ocultar contraseña' : 'Mostrar contraseña'"
              >
                @if (showPassword()) {
                  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M17.94 17.94A10.94 10.94 0 0 1 12 20c-7 0-11-8-11-8a21.77 21.77 0 0 1 5.06-5.94"/>
                    <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a21.8 21.8 0 0 1-2.16 3.19"/>
                    <line x1="1" y1="1" x2="23" y2="23"/>
                  </svg>
                } @else {
                  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                    <circle cx="12" cy="12" r="3"/>
                  </svg>
                }
              </button>
            </div>
          </div>

          @if (error()) {
            <p class="error-msg">{{ error() }}</p>
          }

          <button type="submit" class="ev-btn ev-btn-primary full" [disabled]="loading()">
            {{ loading() ? 'Verificando...' : 'Ingresar al Panel' }}
          </button>

          <div class="portable-box">
            <a
              [href]="portableDownloadUrl"
              class="ev-btn ev-btn-ghost full portable-btn"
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
            <p class="portable-sub">Solo para estaciones de estudiantes · Windows</p>
          </div>
        </form>
      </div>
    </div>
  `,
  styles: `
    .login-page { min-height: 100vh; display: flex; flex-direction: column; background: var(--ev-bg); }
    .login-topbar {
      display: flex; justify-content: space-between; align-items: center;
      padding: 0.9rem 1.5rem; gap: 0.75rem;
    }
    .login-center { flex: 1; display: grid; place-items: center; padding: 1.5rem; }
    .login-card { width: 100%; max-width: 400px; display: flex; flex-direction: column; gap: 1.1rem; padding: 1.85rem; }
    .login-head { display: flex; align-items: center; gap: 0.85rem; margin-bottom: 0.25rem; }
    .logo { width: 42px; height: 42px; border-radius: 10px; object-fit: contain; flex-shrink: 0; }
    h1 { margin: 0; font-size: 1.25rem; }
    .muted { margin: 0.15rem 0 0; color: var(--ev-muted); font-size: 0.82rem; }
    .field { display: flex; flex-direction: column; gap: 0.35rem; font-size: 0.85rem; font-weight: 600; }
    .pass-wrap { display: flex; gap: 0.45rem; align-items: stretch; }
    .pass-input { flex: 1; min-width: 0; }
    .pass-toggle { padding: 0 0.7rem; flex-shrink: 0; }
    .error-msg {
      margin: 0; font-size: 0.82rem; color: var(--ev-danger);
      background: var(--ev-danger-bg); padding: 0.55rem 0.75rem; border-radius: 7px;
    }
    .full { width: 100%; }
    .portable-box {
      margin-top: 0.2rem; padding-top: 1rem; border-top: 1px solid var(--ev-border);
      display: flex; flex-direction: column; align-items: center; gap: 0.4rem;
    }
    .portable-btn { border-color: var(--ev-accent-border); color: var(--ev-accent); }
    .portable-btn:hover { background: var(--ev-accent-soft); border-color: var(--ev-accent); }
    .portable-sub { margin: 0; font-size: 0.76rem; color: var(--ev-muted); text-align: center; }
  `,
})
export class LoginComponent {
  protected readonly portableDownloadUrl =
    'https://github.com/WalterRochaSevilla/EVIDENS/releases/latest/download/EVIDENS_Cliente.exe';
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  protected readonly theme = inject(ThemeService);

  protected readonly email = signal<string>('');
  protected readonly password = signal<string>('');
  protected readonly showPassword = signal<boolean>(false);
  protected readonly loading = signal<boolean>(false);
  protected readonly error = signal<string | null>(null);

  protected togglePassword(): void {
    this.showPassword.update((v) => !v);
  }

  protected onSubmit(): void {
    this.loading.set(true);
    this.error.set(null);
    this.auth.login(this.email(), this.password()).subscribe((res) => {
      this.loading.set(false);
      if (!res.ok) {
        this.error.set(res.error ?? 'Credenciales incorrectas.');
        return;
      }
      void this.router.navigate(['/sesiones']);
    });
  }
}
