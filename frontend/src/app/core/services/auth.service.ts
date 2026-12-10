import { Injectable, computed, signal } from '@angular/core';

import { TeacherUser } from '../models/system.model';

const STORAGE_KEY = 'evidens_teacher_mock';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly currentUser = signal<TeacherUser | null>(this.loadStoredUser());

  readonly user = this.currentUser.asReadonly();
  readonly isAuthenticated = computed(() => this.currentUser() !== null);

  loginMock(email: string, password: string): boolean {
    const cleanEmail = email.trim();
    if (!cleanEmail || !password.trim()) {
      return false;
    }
    const localPart = cleanEmail.split('@')[0] || 'Docente';
    const displayName = localPart
      .replace(/[._-]+/g, ' ')
      .replace(/\b\w/g, (ch) => ch.toUpperCase());

    const teacher: TeacherUser = { name: displayName, email: cleanEmail };
    this.currentUser.set(teacher);
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(teacher));
    return true;
  }

  logout(): void {
    this.currentUser.set(null);
    sessionStorage.removeItem(STORAGE_KEY);
  }

  private loadStoredUser(): TeacherUser | null {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      return raw ? (JSON.parse(raw) as TeacherUser) : null;
    } catch {
      return null;
    }
  }
}
