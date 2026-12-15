import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { App } from './app';
import { routes } from './app.routes';
import { AuthService } from './core/services/auth.service';
import { LoginComponent } from './features/auth/login.component';

describe('App', () => {
  beforeEach(async () => {
    sessionStorage.clear();
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter(routes), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('should hide header and sidebar when not authenticated', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('.app-header')).toBeNull();
    expect(compiled.querySelector('.sidebar')).toBeNull();
  });

  it('should show header with EVIDENS brand and collapsible sidebar after login', () => {
    const auth = TestBed.inject(AuthService);
    auth.setSession('jwt.test.token', { name: 'Docente', email: 'docente@ucb.edu.bo' });
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('.brand-title')?.textContent).toContain('EVIDENS');
    expect(compiled.querySelector('.app-header')?.textContent).toContain('Cerrar sesión');
  });

  it('should render portable client download button on login screen', () => {
    const fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();
    const compiled = fixture.nativeElement as HTMLElement;
    const link = compiled.querySelector('a.portable-btn') as HTMLAnchorElement | null;
    expect(link).not.toBeNull();
    expect(link?.getAttribute('href')).toBe(
      'https://github.com/WalterRochaSevilla/EVIDENS/releases/latest/download/EVIDENS_Cliente.exe',
    );
    expect(link?.getAttribute('rel')).toBe('noopener noreferrer');
    expect(link?.hasAttribute('download')).toBe(true);
    expect(compiled.textContent).toContain('Descargar Cliente Portable (.exe)');
    expect(compiled.textContent).toContain('Solo para estaciones de estudiantes · Windows');
  });
});
