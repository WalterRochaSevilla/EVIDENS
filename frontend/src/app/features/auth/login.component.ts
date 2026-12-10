import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-login',
  imports: [FormsModule],
  template: `
    <div class="login-page">
      <form class="ev-card login-card" (ngSubmit)="onSubmit()">
        <div class="login-head">
          <div class="mark">E</div>
          <div>
            <h1>EVIDENS</h1>
            <p class="muted">Redes de Computadoras I · UCB Cochabamba</p>
          </div>
        </div>

        <label class="field">
          <span>Correo institucional</span>
          <input
            class="ev-input"
            type="email"
            name="email"
            [ngModel]="email()"
            (ngModelChange)="email.set($event)"
            placeholder="docente@ucb.edu.bo"
            required
          />
        </label>

        <label class="field">
          <span>Contraseña</span>
          <input
            class="ev-input"
            type="password"
            name="password"
            [ngModel]="password()"
            (ngModelChange)="password.set($event)"
            placeholder="••••••••"
            required
          />
        </label>

        @if (error()) {
          <p class="error-msg">{{ error() }}</p>
        }

        <button type="submit" class="ev-btn ev-btn-primary full">Ingresar</button>
      </form>
    </div>
  `,
  styles: `
    .login-page {
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 1.5rem;
      background: var(--ev-bg);
    }
    .login-card {
      width: 100%;
      max-width: 390px;
      display: flex;
      flex-direction: column;
      gap: 1.1rem;
      padding: 1.85rem;
    }
    .login-head {
      display: flex;
      align-items: center;
      gap: 0.85rem;
      margin-bottom: 0.35rem;
    }
    .mark {
      width: 40px;
      height: 40px;
      border-radius: 10px;
      background: var(--ev-accent);
      color: #ffffff;
      font-weight: 700;
      font-size: 1.2rem;
      display: grid;
      place-items: center;
      flex-shrink: 0;
    }
    h1 {
      margin: 0;
      font-size: 1.25rem;
      letter-spacing: 0.03em;
    }
    .muted {
      margin: 0.15rem 0 0;
      color: var(--ev-muted);
      font-size: 0.82rem;
    }
    .field {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      font-size: 0.85rem;
      font-weight: 600;
    }
    .error-msg {
      margin: 0;
      font-size: 0.82rem;
      color: var(--ev-danger);
      background: var(--ev-danger-bg);
      padding: 0.55rem 0.75rem;
      border-radius: 7px;
    }
    .full {
      width: 100%;
    }
  `,
})
export class LoginComponent {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly email = signal<string>('docente@ucb.edu.bo');
  protected readonly password = signal<string>('123456');
  protected readonly error = signal<string | null>(null);

  protected onSubmit(): void {
    if (!this.auth.loginMock(this.email(), this.password())) {
      this.error.set('Complete su correo institucional y contraseña.');
      return;
    }
    this.error.set(null);
    void this.router.navigate(['/sesiones']);
  }
}
