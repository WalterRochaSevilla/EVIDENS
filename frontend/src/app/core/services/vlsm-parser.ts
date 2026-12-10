import { ExamType, VlsmGroup } from '../models/system.model';

const GROUP_HEADER_REGEX = /^\s*(GRUPO\s+\d+)\s*$/i;
const CSV_IGNORED_HEADERS = new Set([
  'nombre',
  'nombres',
  'apellido',
  'apellidos',
  'estudiante',
  'estudiantes',
  'alumno',
  'alumnos',
  'name',
  'student',
]);

const EXAM_TYPE_LABELS: Record<ExamType, string> = {
  parcial_1: '1er Parcial',
  parcial_2: '2do Parcial',
  recuperatorio: 'Recuperatorio',
  final: 'Examen Final',
};

/**
 * Construye automáticamente el nombre de sesión/carpeta sin duplicar el tipo de evaluación.
 */
export function buildSessionName(type: ExamType, period: string, parallel: string): string {
  const base = EXAM_TYPE_LABELS[type];
  const cleanPeriod = period.trim();
  const cleanParallel = parallel.trim();
  const parts = [base];
  if (cleanPeriod) parts.push(cleanPeriod);
  const main = parts.join(' - ');
  return cleanParallel ? `${main} (${cleanParallel})` : main;
}

/**
 * Parsea un archivo .txt de distribución VLSM dividido en bloques "GRUPO 1", "GRUPO 2", etc.
 */
export function parseVlsmTxt(rawText: string): VlsmGroup[] {
  const lines = rawText.replace(/\r\n/g, '\n').split('\n');
  const groups: VlsmGroup[] = [];
  let currentName: string | null = null;
  let currentLines: string[] = [];

  for (const line of lines) {
    const match = GROUP_HEADER_REGEX.exec(line);
    if (match) {
      if (currentName) {
        groups.push({ name: currentName, content: currentLines.join('\n').trim(), students: [] });
      }
      currentName = match[1].toUpperCase().replace(/\s+/g, ' ');
      currentLines = [];
    } else if (currentName) {
      currentLines.push(line);
    }
  }

  if (currentName) {
    groups.push({ name: currentName, content: currentLines.join('\n').trim(), students: [] });
  }
  return groups;
}

function extractNamesFromJson(rawText: string): string[] | null {
  try {
    const parsed: unknown = JSON.parse(rawText);
    const list = Array.isArray(parsed)
      ? parsed
      : typeof parsed === 'object' && parsed !== null
        ? ((parsed as Record<string, unknown>)['estudiantes'] ??
          (parsed as Record<string, unknown>)['students'])
        : null;
    if (!Array.isArray(list)) return null;
    return list
      .map((item) => {
        if (typeof item === 'string') return item;
        if (typeof item === 'object' && item !== null) {
          const obj = item as Record<string, unknown>;
          const val = obj['nombre'] ?? obj['apellido'] ?? obj['name'] ?? obj['student'];
          return typeof val === 'string' ? val : '';
        }
        return '';
      })
      .filter((item) => item.trim().length > 0);
  } catch {
    return null;
  }
}

/**
 * Extrae nombres/apellidos desde texto libre (saltos de línea, comas, punto y coma, puntos),
 * archivos .csv/.txt o arreglos .json, eliminando duplicados y encabezados comunes.
 */
export function parseStudentsList(rawText: string): string[] {
  const trimmed = rawText.trim();
  if (!trimmed) return [];

  const rawItems =
    trimmed.startsWith('[') || trimmed.startsWith('{')
      ? (extractNamesFromJson(trimmed) ?? [])
      : trimmed.split(/[\r\n,;.|\t]+/);

  const seen = new Set<string>();
  const cleaned: string[] = [];
  for (const item of rawItems) {
    const value = item.replace(/^[-•*\d)\s]+/, '').trim();
    const key = value.toLowerCase();
    if (!value || CSV_IGNORED_HEADERS.has(key) || seen.has(key)) {
      continue;
    }
    seen.add(key);
    cleaned.push(value);
  }
  return cleaned;
}

/**
 * Distribuye de forma aleatoria y equilibrada la lista de estudiantes entre los grupos VLSM.
 */
export function assignStudentsRandomly(groups: VlsmGroup[], rawStudentsText: string): VlsmGroup[] {
  const names = parseStudentsList(rawStudentsText);
  const resetGroups: VlsmGroup[] = groups.map((g) => ({ ...g, students: [] }));
  if (resetGroups.length === 0 || names.length === 0) {
    return resetGroups;
  }

  const shuffled = [...names];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = secureRandomInt(i + 1);
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }

  shuffled.forEach((student, idx) => {
    resetGroups[idx % resetGroups.length].students.push(student);
  });
  return resetGroups;
}

function secureRandomInt(maxExclusive: number): number {
  if (typeof crypto !== 'undefined' && crypto.getRandomValues) {
    const arr = new Uint32Array(1);
    crypto.getRandomValues(arr);
    return arr[0] % maxExclusive;
  }
  return Math.floor(Math.random() * maxExclusive);
}

/**
 * Genera un token de 9 caracteres (R1-XXXXXX) con 6 caracteres alfanuméricos aleatorios
 * sin caracteres ambiguos (32^6 > 1,073 millones de combinaciones).
 */
export function generateGeneralToken(): string {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let suffix = '';
  for (let i = 0; i < 6; i++) {
    suffix += chars[secureRandomInt(chars.length)];
  }
  return `R1-${suffix}`;
}
