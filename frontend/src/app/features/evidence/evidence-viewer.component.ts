import { Component, ElementRef, OnInit, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';

import { EvidenceItem, SessionEvidenceGroup } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';

interface DeviceCommandsView {
  device: string;
  commands: string[];
}

interface AlertEventView {
  hora: string;
  motivo: string;
  proceso: string;
  ventana: string;
  clip: string;
  detalle: string;
  videoSeg: number | null;
  marcaTiempo: string | null;
}

interface VideoChapterView {
  marcaTiempo: string;
  inicioSeg: number;
  horaReal: string;
  motivo: string;
  clipOrigen: string;
}

interface ClipboardEventView {
  accion: string;
  ventana: string;
  clasificacion: string;
  sospechoso: boolean;
  origen: string;
  contenido: string;
}

@Component({
  selector: 'app-evidence-viewer',
  imports: [FormsModule],
  templateUrl: './evidence-viewer.component.html',
  styleUrl: './evidence-viewer.component.css',
})
export class EvidenceViewerComponent implements OnInit {
  protected readonly sessionService = inject(ExamSessionService);
  private readonly route = inject(ActivatedRoute);
  private readonly videoPlayer = viewChild<ElementRef<HTMLVideoElement>>('videoPlayer');

  protected readonly selectedId = signal<number | null>(null);
  protected readonly searchQuery = signal<string>('');
  protected readonly filterMode = signal<'all' | 'alerts'>('all');
  protected readonly expandedAlertIndex = signal<number | null>(null);

  protected readonly filteredGroups = computed<SessionEvidenceGroup[]>(() => {
    const query = this.searchQuery().trim().toLowerCase();
    const onlyAlerts = this.filterMode() === 'alerts';
    return this.sessionService
      .evidenceGroups()
      .map((group) => ({
        ...group,
        evidences: group.evidences.filter((ev) => {
          const matchesName = !query || ev.student_name.toLowerCase().includes(query);
          const matchesAlert = !onlyAlerts || ev.total_alerts > 0;
          return matchesName && matchesAlert;
        }),
      }))
      .filter((group) => group.evidences.length > 0);
  });

  protected readonly allEvidences = computed<EvidenceItem[]>(() =>
    this.filteredGroups().flatMap((g) => g.evidences)
  );

  protected readonly selectedEvidence = computed<EvidenceItem | null>(() => {
    const list = this.allEvidences();
    if (list.length === 0) return null;
    const id = this.selectedId();
    return (id ? list.find((e) => e.id === id) : null) ?? list[0];
  });

  protected readonly videoChapters = computed<VideoChapterView[]>(() => {
    const current = this.selectedEvidence();
    if (!current) return [];
    const videoObj = current.keylog['video'];
    const rawCaps =
      typeof videoObj === 'object' && videoObj !== null && Array.isArray((videoObj as Record<string, unknown>)['capitulos'])
        ? ((videoObj as Record<string, unknown>)['capitulos'] as Record<string, unknown>[])
        : current.clips;
    return rawCaps.map((cap) => ({
      marcaTiempo: this.asText(cap['marca_tiempo'], '00:00'),
      inicioSeg: Number(cap['inicio_seg'] ?? 0),
      horaReal: this.asText(cap['hora_real'] ?? cap['hora']),
      motivo: this.asText(cap['motivo'], 'INCIDENTE'),
      clipOrigen: this.asText(cap['clip_origen'] ?? cap['archivo']),
    }));
  });

  protected readonly selectedClipboard = computed<ClipboardEventView[]>(() => {
    const raw = this.selectedEvidence()?.keylog['portapapeles'];
    if (!Array.isArray(raw)) return [];
    return raw
      .filter((item): item is Record<string, unknown> => typeof item === 'object' && item !== null)
      .map((ev) => {
        const clasif = this.asText(ev['clasificacion'] ?? ev['origen_tipo']);
        const sospechoso =
          Boolean(ev['sospechoso']) || clasif.toUpperCase().includes('ORIGEN_EXTERNO_SOSPECHOSO');
        return {
          accion: this.asText(ev['accion'], '[CTRL+V]'),
          ventana: this.asText(ev['ventana']),
          clasificacion: clasif || (sospechoso ? 'ORIGEN_EXTERNO_SOSPECHOSO' : 'INTERNO_PT'),
          sospechoso,
          origen: this.asText(ev['proceso_origen'] ?? ev['origen']),
          contenido: this.asText(ev['contenido']),
        };
      });
  });

  protected readonly selectedDevices = computed<DeviceCommandsView[]>(() => {
    const keylog = this.selectedEvidence()?.keylog;
    const raw =
      keylog && typeof keylog['dispositivos'] === 'object'
        ? (keylog['dispositivos'] as Record<string, unknown>)
        : null;
    if (!raw) return [];
    return Object.entries(raw).map(([device, cmds]) => ({
      device,
      commands: Array.isArray(cmds) ? cmds.map((c) => this.asText(c)) : [],
    }));
  });

  protected readonly selectedAlerts = computed<AlertEventView[]>(() => {
    const keylog = this.selectedEvidence()?.keylog;
    const chapters = this.videoChapters();
    const rawList = this.extractRawAlerts(keylog);
    return rawList.map((al) => {
      const clip = this.asText(al['clip']);
      const hora = this.asText(al['hora']);
      const motivo = this.asText(al['motivo'], 'ALERTA');
      const chapter = this.matchVideoChapter(chapters, clip, hora, motivo);
      return {
        hora,
        motivo,
        proceso: this.asText(al['proceso']),
        ventana: this.asText(al['ventana']),
        clip,
        detalle: this.asText(al['detalle']),
        videoSeg: chapter ? chapter.inicioSeg : null,
        marcaTiempo: chapter ? chapter.marcaTiempo : null,
      };
    });
  });

  ngOnInit(): void {
    const queryId = Number(this.route.snapshot.queryParamMap.get('id'));
    if (queryId > 0) this.selectedId.set(queryId);
    this.sessionService.loadEvidences();
  }

  protected selectEvidence(id: number): void {
    this.selectedId.set(id);
    this.expandedAlertIndex.set(null);
  }

  protected toggleAlertAndSeek(index: number, alert: AlertEventView): void {
    this.expandedAlertIndex.update((curr) => (curr === index ? null : index));
    if (alert.videoSeg !== null) {
      this.seekToChapter(alert.videoSeg);
    }
  }

  protected seekToChapter(seconds: number): void {
    const videoEl = this.videoPlayer()?.nativeElement;
    if (!videoEl) return;
    videoEl.currentTime = Math.max(0, seconds);
    const playResult = typeof videoEl.play === 'function' ? videoEl.play() : undefined;
    if (playResult && typeof playResult.catch === 'function') {
      void playResult.catch(() => undefined);
    }
  }

  private extractRawAlerts(keylog: Record<string, unknown> | undefined): Record<string, unknown>[] {
    if (!keylog) return [];
    if (Array.isArray(keylog['alertas']) && keylog['alertas'].length > 0) {
      return keylog['alertas'].filter(
        (item): item is Record<string, unknown> => typeof item === 'object' && item !== null
      );
    }
    const crono = Array.isArray(keylog['cronologia']) ? keylog['cronologia'] : [];
    return crono.filter(
      (item): item is Record<string, unknown> =>
        typeof item === 'object' && item !== null && item['tipo'] === 'alerta'
    );
  }

  private matchVideoChapter(
    chapters: VideoChapterView[],
    clip: string,
    hora: string,
    motivo: string
  ): VideoChapterView | null {
    if (clip && clip !== 'sin_clip') {
      const byClip = chapters.find((c) => c.clipOrigen === clip);
      if (byClip) return byClip;
    }
    return chapters.find((c) => c.horaReal === hora && c.motivo === motivo) ?? null;
  }

  private asText(value: unknown, fallback = ''): string {
    if (typeof value === 'string') return value;
    if (typeof value === 'number' || typeof value === 'boolean') return String(value);
    return fallback;
  }
}
