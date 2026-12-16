import { EvidenceItem, SessionEvidenceGroup } from '../../core/models/system.model';

export type FolderCategory = 'all' | 'parciales' | 'recuperatorios' | 'finales';
export type StatusFilterMode = 'all' | 'alerts' | 'annulled';

export interface DeviceCommandsView {
  device: string;
  commands: string[];
}

export interface AlertEventView {
  hora: string;
  motivo: string;
  proceso: string;
  ventana: string;
  clip: string;
  detalle: string;
  videoSeg: number | null;
  marcaTiempo: string | null;
}

export interface VideoChapterView {
  marcaTiempo: string;
  inicioSeg: number;
  horaReal: string;
  motivo: string;
  clipOrigen: string;
}

export interface ClipboardEventView {
  accion: string;
  ventana: string;
  clasificacion: string;
  sospechoso: boolean;
  origen: string;
  contenido: string;
}

export interface PageSlice<T> {
  items: T[];
  page: number;
  totalPages: number;
  start: number;
  end: number;
  total: number;
}

export function asText(value: unknown, fallback = ''): string {
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return fallback;
}

export function classifySessionFolder(group: SessionEvidenceGroup): Exclude<FolderCategory, 'all'> {
  const raw = `${group.exam_type ?? ''} ${group.session_name}`.toLowerCase();
  if (raw.includes('recuperatorio') || raw.includes('recu')) return 'recuperatorios';
  if (raw.includes('final')) return 'finales';
  return 'parciales';
}

export function isEvidenceAnnulled(ev: EvidenceItem): boolean {
  return ev.estado_sesion.toUpperCase().includes('ANULAD') || Boolean(ev.annulment_reason?.trim());
}

export function paginateList<T>(list: readonly T[], requestedPage: number, pageSize: number): PageSlice<T> {
  const total = list.length;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const page = Math.min(Math.max(1, requestedPage), totalPages);
  const startIdx = (page - 1) * pageSize;
  const items = list.slice(startIdx, startIdx + pageSize);
  return {
    items,
    page,
    totalPages,
    start: total === 0 ? 0 : startIdx + 1,
    end: startIdx + items.length,
    total,
  };
}

export function extractVideoChapters(ev: EvidenceItem | null): VideoChapterView[] {
  if (!ev) return [];
  const videoObj = ev.keylog['video'];
  const rawCaps =
    typeof videoObj === 'object' && videoObj !== null && Array.isArray((videoObj as Record<string, unknown>)['capitulos'])
      ? ((videoObj as Record<string, unknown>)['capitulos'] as Record<string, unknown>[])
      : ev.clips;
  return rawCaps.map((cap) => ({
    marcaTiempo: asText(cap['marca_tiempo'], '00:00'),
    inicioSeg: Number(cap['inicio_seg'] ?? 0),
    horaReal: asText(cap['hora_real'] ?? cap['hora']),
    motivo: asText(cap['motivo'], 'INCIDENTE'),
    clipOrigen: asText(cap['clip_origen'] ?? cap['archivo']),
  }));
}

export function extractClipboardEvents(ev: EvidenceItem | null): ClipboardEventView[] {
  const raw = ev?.keylog['portapapeles'];
  if (!Array.isArray(raw)) return [];
  return raw
    .filter((item): item is Record<string, unknown> => typeof item === 'object' && item !== null)
    .map((item) => {
      const clasif = asText(item['clasificacion'] ?? item['origen_tipo']);
      const sospechoso =
        Boolean(item['sospechoso']) || clasif.toUpperCase().includes('ORIGEN_EXTERNO_SOSPECHOSO');
      return {
        accion: asText(item['accion'], '[CTRL+V]'),
        ventana: asText(item['ventana']),
        clasificacion: clasif || (sospechoso ? 'ORIGEN_EXTERNO_SOSPECHOSO' : 'INTERNO_PT'),
        sospechoso,
        origen: asText(item['proceso_origen'] ?? item['origen']),
        contenido: asText(item['contenido']),
      };
    });
}

export function extractDeviceCommands(ev: EvidenceItem | null): DeviceCommandsView[] {
  const keylog = ev?.keylog;
  const raw =
    keylog && typeof keylog['dispositivos'] === 'object' && keylog['dispositivos'] !== null
      ? (keylog['dispositivos'] as Record<string, unknown>)
      : null;
  if (!raw) return [];
  return Object.entries(raw).map(([device, cmds]) => ({
    device,
    commands: Array.isArray(cmds) ? cmds.map((c) => asText(c)) : [],
  }));
}

export function extractAlertEvents(
  ev: EvidenceItem | null,
  chapters: VideoChapterView[]
): AlertEventView[] {
  const keylog = ev?.keylog;
  if (!keylog) return [];
  const rawList = readRawAlerts(keylog);
  return rawList.map((al) => {
    const clip = asText(al['clip']);
    const hora = asText(al['hora']);
    const motivo = asText(al['motivo'], 'ALERTA');
    const chapter = matchChapter(chapters, clip, hora, motivo);
    return {
      hora,
      motivo,
      proceso: asText(al['proceso']),
      ventana: asText(al['ventana']),
      clip,
      detalle: asText(al['detalle']),
      videoSeg: chapter ? chapter.inicioSeg : null,
      marcaTiempo: chapter ? chapter.marcaTiempo : null,
    };
  });
}

function readRawAlerts(keylog: Record<string, unknown>): Record<string, unknown>[] {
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

function matchChapter(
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
