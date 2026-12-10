import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { NavItem } from './core/models/system.model';
import { AuthService } from './core/services/auth.service';
import { ExamSessionService } from './core/services/exam-session.service';
import { ThemeService } from './core/services/theme.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  protected readonly auth = inject(AuthService);
  protected readonly theme = inject(ThemeService);
  protected readonly sessionService = inject(ExamSessionService);
  private readonly router = inject(Router);

  protected readonly menuOpen = signal<boolean>(this.isWideViewport());

  protected readonly navItems: readonly NavItem[] = [
    { label: 'Sesión de Examen', route: '/sesiones' },
    { label: 'Monitor en Vivo', route: '/monitor' },
    { label: 'Evidencias', route: '/evidencias' },
  ];

  protected toggleMenu(): void {
    this.menuOpen.update((open) => !open);
  }

  protected onNavClick(): void {
    if (!this.isWideViewport()) {
      this.menuOpen.set(false);
    }
  }

  protected logout(): void {
    this.auth.logout();
    void this.router.navigate(['/']);
  }

  private isWideViewport(): boolean {
    return typeof window === 'undefined' ? true : window.innerWidth > 900;
  }
}
