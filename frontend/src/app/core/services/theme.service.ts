import { Injectable, effect, signal } from '@angular/core';

const THEME_STORAGE_KEY = 'evidens_theme';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly darkMode = signal<boolean>(this.loadInitialTheme());

  readonly isDark = this.darkMode.asReadonly();

  constructor() {
    effect(() => {
      const dark = this.darkMode();
      if (typeof document !== 'undefined') {
        document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
      }
      try {
        localStorage.setItem(THEME_STORAGE_KEY, dark ? 'dark' : 'light');
      } catch {
        // Ignorar si almacenamiento local no está disponible
      }
    });
  }

  toggle(): void {
    this.darkMode.update((current) => !current);
  }

  private loadInitialTheme(): boolean {
    try {
      const saved = localStorage.getItem(THEME_STORAGE_KEY);
      if (saved === 'dark') return true;
      if (saved === 'light') return false;
    } catch {
      return false;
    }
    return false;
  }
}
