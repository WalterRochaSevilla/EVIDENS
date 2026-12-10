import { VlsmGroup } from '../models/system.model';

const GROUP_HEADER_REGEX = /^\s*(GRUPO\s+\d+)\s*$/i;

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

/**
 * Distribuye de forma aleatoria y equilibrada la lista de estudiantes entre los grupos VLSM.
 */
export function assignStudentsRandomly(groups: VlsmGroup[], rawStudentsText: string): VlsmGroup[] {
  const names = rawStudentsText
    .split(/[\r\n,;]+/)
    .map((item) => item.trim())
    .filter((item) => item.length > 0);

  const resetGroups: VlsmGroup[] = groups.map((g) => ({ ...g, students: [] }));
  if (resetGroups.length === 0 || names.length === 0) {
    return resetGroups;
  }

  const shuffled = [...names];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }

  shuffled.forEach((student, idx) => {
    resetGroups[idx % resetGroups.length].students.push(student);
  });
  return resetGroups;
}

/**
 * Genera un código general corto y legible para proyectar en el aula (ej. RED1-7K4M).
 */
export function generateGeneralToken(): string {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let suffix = '';
  for (let i = 0; i < 4; i++) {
    suffix += chars[Math.floor(Math.random() * chars.length)];
  }
  return `RED1-${suffix}`;
}
