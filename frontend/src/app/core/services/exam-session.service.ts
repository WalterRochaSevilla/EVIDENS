import { Injectable, computed, signal } from '@angular/core';

import { ActiveExamSession, ExamType, VlsmGroup } from '../models/system.model';

export interface CreateSessionPayload {
  name: string;
  type: ExamType;
  generalToken: string;
  durationMinutes: number;
  vlsmGroups: VlsmGroup[];
  instructionsFileName: string | null;
  topologyFileName: string | null;
}

@Injectable({ providedIn: 'root' })
export class ExamSessionService {
  private readonly activeSessionSignal = signal<ActiveExamSession | null>(null);
  private readonly finishedSessionsSignal = signal<ActiveExamSession[]>([]);

  readonly activeSession = this.activeSessionSignal.asReadonly();
  readonly finishedSessions = this.finishedSessionsSignal.asReadonly();
  readonly hasActiveSession = computed(() => this.activeSessionSignal() !== null);

  createSession(payload: CreateSessionPayload): boolean {
    // Regla de negocio: solo puede existir una sesión activa a la vez en Redes I
    if (this.activeSessionSignal() !== null) {
      return false;
    }

    const session: ActiveExamSession = {
      id: crypto.randomUUID(),
      name: payload.name.trim(),
      type: payload.type,
      generalToken: payload.generalToken.trim().toUpperCase(),
      durationMinutes: payload.durationMinutes,
      createdAt: new Date().toLocaleString('es-BO'),
      vlsmGroups: payload.vlsmGroups,
      instructionsFileName: payload.instructionsFileName,
      topologyFileName: payload.topologyFileName,
      usesDefaultTopology: payload.topologyFileName === null,
    };

    this.activeSessionSignal.set(session);
    return true;
  }

  finishActiveSession(): void {
    const current = this.activeSessionSignal();
    if (!current) {
      return;
    }
    this.finishedSessionsSignal.update((list) => [current, ...list]);
    this.activeSessionSignal.set(null);
  }
}
