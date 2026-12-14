import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, map, of, tap } from 'rxjs';

import { environment } from '../../../environments/environment';
import { TeacherUser } from '../models/system.model';

const USER_STORAGE_KEY = 'evidens_teacher_user';
const TOKEN_STORAGE_KEY = 'evidens_jwt_token';

interface LoginApiResponse {
  access_token: string;
  token_type: string;
  user: TeacherUser;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly currentUser = signal<TeacherUser | null>(this.loadStoredUser());
  private readonly currentToken = signal<string | null>(this.loadStoredToken());

  readonly user = this.currentUser.asReadonly();
  readonly token = this.currentToken.asReadonly();
  readonly isAuthenticated = computed(
    () => this.currentUser() !== null && Boolean(this.currentToken())
  );

  login(email: string, password: string): Observable<{ ok: boolean; error?: string }> {
    const cleanEmail = email.trim();
    if (!cleanEmail || !password) {
      return of({ ok: false, error: 'Complete su correo institucional y contraseña.' });
    }
    return this.http
      .post<LoginApiResponse>(`${environment.apiUrl}/api/v1/auth/login`, {
        email: cleanEmail,
        password,
      })
      .pipe(
        tap((resp) => this.persistSession(resp.access_token, resp.user)),
        map(() => ({ ok: true })),
        catchError((err: { error?: { detail?: string }; status?: number }) => {
          const msg =
            err?.status === 0
              ? 'No se pudo conectar con el servidor de autenticación EVIDENS.'
              : (err?.error?.detail ?? 'Correo o contraseña incorrectos.');
          return of({ ok: false, error: msg });
        })
      );
  }

  setSession(token: string, teacher: TeacherUser): void {
    this.persistSession(token, teacher);
  }

  logout(): void {
    this.currentUser.set(null);
    this.currentToken.set(null);
    sessionStorage.removeItem(USER_STORAGE_KEY);
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }

  private persistSession(token: string, teacher: TeacherUser): void {
    this.currentToken.set(token);
    this.currentUser.set(teacher);
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    sessionStorage.setItem(USER_STORAGE_KEY, JSON.stringify(teacher));
  }

  private loadStoredUser(): TeacherUser | null {
    try {
      const raw = sessionStorage.getItem(USER_STORAGE_KEY);
      return raw ? (JSON.parse(raw) as TeacherUser) : null;
    } catch {
      return null;
    }
  }

  private loadStoredToken(): string | null {
    try {
      return sessionStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  }
}
