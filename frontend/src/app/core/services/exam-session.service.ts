import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { catchError, of } from 'rxjs';

import { environment } from '../../../environments/environment';
import { ActiveExamSession, ExamType, StationSummary, VlsmGroup } from '../models/system.model';

export interface CreateSessionPayload {
  name: string;
  type: ExamType;
  general_token: string;
  duration_minutes: number;
  vlsm_groups: VlsmGroup[];
  instructions_file_name: string | null;
  topology_file_name: string | null;
  blocked_domains?: string[];
  monitored_keywords?: string[];
}

@Injectable({ providedIn: 'root' })
export class ExamSessionService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/api/v1/sessions`;

  private readonly activeSessionSignal = signal<ActiveExamSession | null>(null);
  private readonly finishedSessionsSignal = signal<ActiveExamSession[]>([]);
  private readonly stationsSignal = signal<StationSummary[]>([]);
  private readonly errorSignal = signal<string | null>(null);
  private readonly busySignal = signal<boolean>(false);

  readonly activeSession = this.activeSessionSignal.asReadonly();
  readonly finishedSessions = this.finishedSessionsSignal.asReadonly();
  readonly stations = this.stationsSignal.asReadonly();
  readonly error = this.errorSignal.asReadonly();
  readonly busy = this.busySignal.asReadonly();
  readonly hasActiveSession = computed(() => this.activeSessionSignal() !== null);

  loadActiveSession(): void {
    this.http
      .get<ActiveExamSession | null>(`${this.baseUrl}/active`)
      .pipe(catchError(() => of(null)))
      .subscribe((session) => {
        this.activeSessionSignal.set(session);
        if (session) {
          this.loadStations(session.id);
        } else {
          this.stationsSignal.set([]);
        }
      });
  }

  loadFinishedSessions(): void {
    this.http
      .get<ActiveExamSession[]>(`${this.baseUrl}/finished`)
      .pipe(catchError(() => of([])))
      .subscribe((list) => this.finishedSessionsSignal.set(list));
  }

  createSession(payload: CreateSessionPayload): void {
    this.busySignal.set(true);
    this.errorSignal.set(null);
    this.http
      .post<ActiveExamSession>(this.baseUrl, payload)
      .pipe(
        catchError((err: { error?: { detail?: string } }) => {
          this.errorSignal.set(
            err?.error?.detail ?? 'No se pudo crear la sesión. Verifique que el servidor esté activo.'
          );
          return of(null);
        })
      )
      .subscribe((created) => {
        if (created) {
          this.activeSessionSignal.set(created);
          this.stationsSignal.set([]);
        }
        this.busySignal.set(false);
      });
  }

  finishActiveSession(): void {
    const current = this.activeSessionSignal();
    if (!current) {
      return;
    }
    this.busySignal.set(true);
    this.http
      .post<ActiveExamSession>(`${this.baseUrl}/${current.id}/finish`, {})
      .pipe(catchError(() => of(null)))
      .subscribe((finished) => {
        if (finished) {
          this.finishedSessionsSignal.update((list) => [finished, ...list]);
          this.activeSessionSignal.set(null);
          this.stationsSignal.set([]);
        }
        this.busySignal.set(false);
      });
  }

  loadStations(sessionId: number): void {
    this.http
      .get<StationSummary[]>(`${this.baseUrl}/${sessionId}/stations`)
      .pipe(catchError(() => of([])))
      .subscribe((list) => this.stationsSignal.set(list));
  }

  enableStation(tokenId: number): void {
    this.http
      .post<StationSummary>(`${this.baseUrl}/stations/${tokenId}/enable`, {})
      .pipe(catchError(() => of(null)))
      .subscribe((updated) => {
        if (updated) {
          this.stationsSignal.update((list) =>
            list.map((s) => (s.token_id === updated.token_id ? updated : s))
          );
        }
      });
  }
}
