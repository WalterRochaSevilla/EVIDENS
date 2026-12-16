import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, map, of } from 'rxjs';

import { environment } from '../../../environments/environment';
import {
  ActiveExamSession,
  ExamType,
  SessionEvidenceGroup,
  StationSummary,
  VlsmGroup,
} from '../models/system.model';
import { AuthService } from './auth.service';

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

export interface SessionUploadFiles {
  instructionsFile?: File | null;
  topologyFile?: File | null;
}

@Injectable({ providedIn: 'root' })
export class ExamSessionService {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);
  private readonly baseUrl = `${environment.apiUrl}/api/v1/sessions`;
  private readonly evidenceUrl = `${environment.apiUrl}/api/v1/evidence`;

  private readonly activeSessionSignal = signal<ActiveExamSession | null>(null);
  private readonly finishedSessionsSignal = signal<ActiveExamSession[]>([]);
  private readonly stationsSignal = signal<StationSummary[]>([]);
  private readonly evidenceGroupsSignal = signal<SessionEvidenceGroup[]>([]);
  private readonly errorSignal = signal<string | null>(null);
  private readonly busySignal = signal<boolean>(false);
  private readonly remainingSecondsSignal = signal<number>(0);
  private readonly wsConnectedSignal = signal<boolean>(false);
  private sessionEndsAtMs = 0;
  private monitorSocket: WebSocket | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private monitoredSessionId: number | null = null;

  readonly activeSession = this.activeSessionSignal.asReadonly();
  readonly finishedSessions = this.finishedSessionsSignal.asReadonly();
  readonly stations = this.stationsSignal.asReadonly();
  readonly evidenceGroups = this.evidenceGroupsSignal.asReadonly();
  readonly error = this.errorSignal.asReadonly();
  readonly busy = this.busySignal.asReadonly();
  readonly wsConnected = this.wsConnectedSignal.asReadonly();
  readonly remainingSeconds = this.remainingSecondsSignal.asReadonly();
  readonly formattedCountdown = computed(() => {
    const total = Math.max(0, this.remainingSecondsSignal());
    const hrs = Math.floor(total / 3600);
    const mins = Math.floor((total % 3600) / 60);
    const secs = total % 60;
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${pad(hrs)}:${pad(mins)}:${pad(secs)}`;
  });
  readonly hasActiveSession = computed(() => this.activeSessionSignal() !== null);

  constructor() {
    if (typeof window !== 'undefined') {
      setInterval(() => this.tickCountdown(), 1000);
    }
  }

  loadActiveSession(): void {
    this.http
      .get<ActiveExamSession | null>(`${this.baseUrl}/active`)
      .pipe(catchError(() => of(null)))
      .subscribe((session) => {
        this.setActiveSession(session);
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

  loadEvidences(): void {
    this.http
      .get<SessionEvidenceGroup[]>(this.evidenceUrl)
      .pipe(catchError(() => of([])))
      .subscribe((groups) => this.evidenceGroupsSignal.set(groups));
  }

  getDownloadUrl(evidenceId: number, kind: 'zip' | 'pkt' | 'video' | 'json' | 'txt'): string {
    const base = `${this.evidenceUrl}/${evidenceId}/download/${kind}`;
    const jwt = this.auth.token();
    return jwt ? `${base}?token=${encodeURIComponent(jwt)}` : base;
  }

  fetchSessionFile(
    sessionId: number,
    kind: 'instructions' | 'topology',
    fileName: string
  ): Observable<File | null> {
    return this.http
      .get(`${this.baseUrl}/${sessionId}/files/${kind}`, { responseType: 'blob' })
      .pipe(
        map((blob) => new File([blob], fileName, { type: blob.type || 'application/octet-stream' })),
        catchError(() => of(null))
      );
  }

  buildMonitorWsUrl(sessionId: number): string {
    const wsBase = environment.apiUrl.replace(/^https:/i, 'wss:').replace(/^http:/i, 'ws:');
    const jwt = this.auth.token() ?? '';
    return `${wsBase}/ws/monitor/teacher/${sessionId}?token=${encodeURIComponent(jwt)}`;
  }

  connectMonitorSocket(sessionId: number): void {
    if (typeof WebSocket === 'undefined' || !this.auth.token()) return;
    if (this.monitoredSessionId === sessionId && this.monitorSocket) return;
    this.disconnectMonitorSocket();
    this.monitoredSessionId = sessionId;
    this.openSocket(sessionId);
  }

  disconnectMonitorSocket(): void {
    this.monitoredSessionId = null;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.monitorSocket) {
      this.monitorSocket.onclose = null;
      this.monitorSocket.close();
      this.monitorSocket = null;
    }
    this.wsConnectedSignal.set(false);
  }

  private openSocket(sessionId: number): void {
    try {
      const ws = new WebSocket(this.buildMonitorWsUrl(sessionId));
      this.monitorSocket = ws;
      ws.onopen = () => this.wsConnectedSignal.set(true);
      ws.onmessage = (evt) => this.handleWsMessage(sessionId, String(evt.data ?? ''));
      ws.onerror = () => ws.close();
      ws.onclose = () => {
        this.wsConnectedSignal.set(false);
        this.monitorSocket = null;
        if (this.monitoredSessionId === sessionId) {
          this.reconnectTimer = setTimeout(() => this.openSocket(sessionId), 4000);
        }
      };
    } catch {
      this.wsConnectedSignal.set(false);
    }
  }

  private handleWsMessage(sessionId: number, raw: string): void {
    try {
      const msg = JSON.parse(raw) as { type?: string };
      if (msg.type === 'session_updated') {
        this.loadActiveSession();
        return;
      }
      if (msg.type && msg.type !== 'pong') {
        this.loadStations(sessionId);
      }
    } catch {
      this.loadStations(sessionId);
    }
  }

  createSession(payload: CreateSessionPayload, files?: SessionUploadFiles): void {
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
        if (!created) {
          this.busySignal.set(false);
          return;
        }
        this.setActiveSession(created);
        this.stationsSignal.set([]);
        const hasFiles = Boolean(files?.instructionsFile || files?.topologyFile);
        if (!hasFiles) {
          this.busySignal.set(false);
          return;
        }
        this.uploadSessionFiles(created.id, files?.instructionsFile ?? null, files?.topologyFile ?? null);
      });
  }

  uploadSessionFiles(
    sessionId: number,
    instructionsFile: File | null,
    topologyFile: File | null
  ): void {
    const form = new FormData();
    if (instructionsFile) form.append('instructions_file', instructionsFile);
    if (topologyFile) form.append('topology_file', topologyFile);
    this.http
      .post<{ instructions_file_name: string | null; topology_file_name: string | null }>(
        `${this.baseUrl}/${sessionId}/files`,
        form
      )
      .pipe(catchError(() => of(null)))
      .subscribe((res) => {
        if (res) {
          this.activeSessionSignal.update((curr) =>
            curr
              ? {
                  ...curr,
                  instructions_file_name: res.instructions_file_name ?? curr.instructions_file_name,
                  topology_file_name: res.topology_file_name ?? curr.topology_file_name,
                  uses_default_topology: !res.topology_file_name,
                }
              : curr
          );
        }
        this.busySignal.set(false);
      });
  }

  finishActiveSession(): void {
    const current = this.activeSessionSignal();
    if (!current) return;
    this.busySignal.set(true);
    this.http
      .post<ActiveExamSession>(`${this.baseUrl}/${current.id}/finish`, {})
      .pipe(catchError(() => of(null)))
      .subscribe((finished) => {
        if (finished) {
          this.finishedSessionsSignal.update((list) => [finished, ...list]);
          this.setActiveSession(null);
          this.stationsSignal.set([]);
        }
        this.busySignal.set(false);
      });
  }

  adjustSessionTime(sessionId: number, deltaMinutes: number): void {
    if (!deltaMinutes) return;
    this.http
      .post<ActiveExamSession>(`${this.baseUrl}/${sessionId}/adjust-time`, {
        delta_minutes: deltaMinutes,
      })
      .pipe(catchError(() => of(null)))
      .subscribe((updated) => {
        if (updated) this.setActiveSession(updated);
      });
  }

  loadStations(sessionId: number): void {
    this.http
      .get<StationSummary[]>(`${this.baseUrl}/${sessionId}/stations`)
      .pipe(catchError(() => of(null)))
      .subscribe((list) => {
        if (list !== null) {
          this.stationsSignal.set(list);
        }
      });
  }

  enableStation(tokenId: number): void {
    this.postStationUpdate(`${this.baseUrl}/stations/${tokenId}/enable`, {});
  }

  finishStation(tokenId: number): void {
    this.postStationUpdate(`${this.baseUrl}/stations/${tokenId}/finish`, {});
  }

  annulStation(tokenId: number, motivo = ''): void {
    this.postStationUpdate(`${this.baseUrl}/stations/${tokenId}/annul`, {
      motivo: motivo.trim(),
    });
  }

  addStationObservation(tokenId: number, texto: string, refreshEvidences = false): void {
    const clean = texto.trim();
    if (!clean) return;
    this.http
      .post<StationSummary>(`${this.baseUrl}/stations/${tokenId}/observations`, { texto: clean })
      .pipe(catchError(() => of(null)))
      .subscribe((updated) => {
        if (!updated) return;
        this.stationsSignal.update((list) =>
          list.map((s) => (s.token_id === updated.token_id ? updated : s))
        );
        if (refreshEvidences) {
          this.loadEvidences();
        }
      });
  }

  adjustStationTime(tokenId: number, deltaMinutes: number): void {
    if (!deltaMinutes) return;
    this.postStationUpdate(`${this.baseUrl}/stations/${tokenId}/adjust-time`, {
      delta_minutes: deltaMinutes,
    });
  }

  private setActiveSession(session: ActiveExamSession | null): void {
    this.activeSessionSignal.set(session);
    if (!session) {
      this.sessionEndsAtMs = 0;
      this.remainingSecondsSignal.set(0);
      return;
    }
    const remSec =
      typeof session.remaining_seconds === 'number'
        ? session.remaining_seconds
        : session.duration_minutes * 60;
    this.sessionEndsAtMs = Date.now() + Math.max(0, remSec) * 1000;
    this.remainingSecondsSignal.set(Math.max(0, remSec));
  }

  private tickCountdown(): void {
    if (!this.activeSessionSignal() || this.sessionEndsAtMs <= 0) return;
    const left = Math.max(0, Math.round((this.sessionEndsAtMs - Date.now()) / 1000));
    this.remainingSecondsSignal.set(left);
  }

  private postStationUpdate(url: string, body: Record<string, unknown>): void {
    this.http
      .post<StationSummary>(url, body)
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
