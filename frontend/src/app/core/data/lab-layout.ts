import { StationSummary } from '../models/system.model';

export type SeatZone = 'fija' | 'laptop' | 'docente';

export interface LabSeat {
  id: string;
  label: string;
  zone: SeatZone;
  xPct: number;
  yPct: number;
}

export interface OccupiedSeat {
  seat: LabSeat;
  station: StationSummary | null;
  boundMac: string | null;
  isTemporaryPlacement: boolean;
}

/**
 * Distribución física real del laboratorio de Redes I (UCB Cochabamba):
 * - 8 mesas semicirculares × 3 estaciones fijas (24 PCs)
 * - 1 mesa central en forma de 8/maní para 5 laptops
 * - 1 estación fija en el escritorio docente (cedible durante examen)
 * Coordenadas en porcentaje sobre un plano 1000×620.
 */
export const LAB_SEATS: readonly LabSeat[] = [
  // Escritorio Docente (arriba derecha)
  { id: 'DOC-1', label: 'Docente', zone: 'docente', xPct: 87.2, yPct: 12.2 },

  // Isla Izquierda Superior (Mesa 1 arriba, Mesa 2 abajo)
  { id: 'M1-1', label: 'M1-1', zone: 'fija', xPct: 12.8, yPct: 24.5 },
  { id: 'M1-2', label: 'M1-2', zone: 'fija', xPct: 21.5, yPct: 22.8 },
  { id: 'M1-3', label: 'M1-3', zone: 'fija', xPct: 30.2, yPct: 24.5 },
  { id: 'M2-1', label: 'M2-1', zone: 'fija', xPct: 12.8, yPct: 44.5 },
  { id: 'M2-2', label: 'M2-2', zone: 'fija', xPct: 21.5, yPct: 46.2 },
  { id: 'M2-3', label: 'M2-3', zone: 'fija', xPct: 30.2, yPct: 44.5 },

  // Isla Izquierda Inferior (Mesa 3 arriba, Mesa 4 abajo)
  { id: 'M3-1', label: 'M3-1', zone: 'fija', xPct: 12.8, yPct: 65.5 },
  { id: 'M3-2', label: 'M3-2', zone: 'fija', xPct: 21.5, yPct: 63.8 },
  { id: 'M3-3', label: 'M3-3', zone: 'fija', xPct: 30.2, yPct: 65.5 },
  { id: 'M4-1', label: 'M4-1', zone: 'fija', xPct: 12.8, yPct: 85.5 },
  { id: 'M4-2', label: 'M4-2', zone: 'fija', xPct: 21.5, yPct: 87.2 },
  { id: 'M4-3', label: 'M4-3', zone: 'fija', xPct: 30.2, yPct: 85.5 },

  // Mesa Central en forma de 8 / maní (5 estaciones móviles / laptops)
  { id: 'C-1', label: 'C-1', zone: 'laptop', xPct: 50.0, yPct: 28.5 },
  { id: 'C-2', label: 'C-2', zone: 'laptop', xPct: 44.2, yPct: 44.5 },
  { id: 'C-3', label: 'C-3', zone: 'laptop', xPct: 55.8, yPct: 44.5 },
  { id: 'C-4', label: 'C-4', zone: 'laptop', xPct: 44.2, yPct: 67.5 },
  { id: 'C-5', label: 'C-5', zone: 'laptop', xPct: 55.8, yPct: 67.5 },

  // Isla Derecha Superior (Mesa 5 arriba, Mesa 6 abajo)
  { id: 'M5-1', label: 'M5-1', zone: 'fija', xPct: 69.8, yPct: 27.5 },
  { id: 'M5-2', label: 'M5-2', zone: 'fija', xPct: 78.5, yPct: 25.8 },
  { id: 'M5-3', label: 'M5-3', zone: 'fija', xPct: 87.2, yPct: 27.5 },
  { id: 'M6-1', label: 'M6-1', zone: 'fija', xPct: 69.8, yPct: 46.8 },
  { id: 'M6-2', label: 'M6-2', zone: 'fija', xPct: 78.5, yPct: 48.5 },
  { id: 'M6-3', label: 'M6-3', zone: 'fija', xPct: 87.2, yPct: 46.8 },

  // Isla Derecha Inferior (Mesa 7 arriba, Mesa 8 abajo)
  { id: 'M7-1', label: 'M7-1', zone: 'fija', xPct: 69.8, yPct: 66.5 },
  { id: 'M7-2', label: 'M7-2', zone: 'fija', xPct: 78.5, yPct: 64.8 },
  { id: 'M7-3', label: 'M7-3', zone: 'fija', xPct: 87.2, yPct: 66.5 },
  { id: 'M8-1', label: 'M8-1', zone: 'fija', xPct: 69.8, yPct: 85.8 },
  { id: 'M8-2', label: 'M8-2', zone: 'fija', xPct: 78.5, yPct: 87.5 },
  { id: 'M8-3', label: 'M8-3', zone: 'fija', xPct: 87.2, yPct: 85.8 },
];

function normalizeMac(mac: string | null | undefined): string {
  return (mac ?? '').trim().toUpperCase().replace(/-/g, ':');
}

/**
 * Genera etiquetas cortas para el mapa priorizando el primer apellido (ej. "Rocha").
 * Si hay homónimos del primer apellido ("Quiroga Sanchez" y "Quiroga Zambrana"),
 * agrega inicial del segundo apellido ("Quiroga S.", "Quiroga Z.") y del nombre si ambos coinciden.
 */
export function buildDisambiguatedLabels(stations: readonly StationSummary[]): Map<number, string> {
  const parsed = stations.map((st) => ({
    id: st.token_id,
    parts: st.student_name.trim().split(/\s+/).filter((p) => p.length > 0),
  }));

  const countFirst = new Map<string, number>();
  const countTwo = new Map<string, number>();
  for (const item of parsed) {
    const k1 = (item.parts[0] ?? '').toLowerCase();
    const k2 = `${k1}|${(item.parts[1] ?? '').toLowerCase()}`;
    countFirst.set(k1, (countFirst.get(k1) ?? 0) + 1);
    countTwo.set(k2, (countTwo.get(k2) ?? 0) + 1);
  }

  const result = new Map<number, string>();
  for (const item of parsed) {
    const [p1 = '', p2 = '', p3 = ''] = item.parts;
    const k1 = p1.toLowerCase();
    const k2 = `${k1}|${p2.toLowerCase()}`;
    let label = p1;
    if ((countFirst.get(k1) ?? 0) > 1 && p2) {
      label = `${p1} ${p2[0].toUpperCase()}.`;
      if ((countTwo.get(k2) ?? 0) > 1 && p3) {
        label = `${p1} ${p2[0].toUpperCase()}. ${p3[0].toUpperCase()}.`;
      }
    }
    result.set(item.id, label);
  }
  return result;
}

/**
 * Asocia cada estación conectada a su puesto fijo por MAC (si existe mapeo);
 * las laptops o estaciones sin MAC fija se ubican automáticamente en la mesa central o puestos libres.
 */
export function mapStationsToLabSeats(
  stations: readonly StationSummary[],
  seatMacMap: Record<string, string>
): OccupiedSeat[] {
  const occupied = new Map<string, { station: StationSummary; temporary: boolean }>();
  const macToSeat = new Map<string, string>();

  for (const [seatId, mac] of Object.entries(seatMacMap)) {
    const clean = normalizeMac(mac);
    if (clean) macToSeat.set(clean, seatId);
  }

  const unmapped: StationSummary[] = [];
  for (const st of stations) {
    const matchedSeat = macToSeat.get(normalizeMac(st.station_mac));
    if (matchedSeat && !occupied.has(matchedSeat)) {
      occupied.set(matchedSeat, { station: st, temporary: false });
    } else {
      unmapped.push(st);
    }
  }

  const fallbackOrder = [
    ...LAB_SEATS.filter((s) => s.zone === 'laptop'),
    ...LAB_SEATS.filter((s) => s.zone === 'fija'),
    ...LAB_SEATS.filter((s) => s.zone === 'docente'),
  ];

  for (const st of unmapped) {
    const freeSeat = fallbackOrder.find((s) => !occupied.has(s.id));
    if (freeSeat) {
      occupied.set(freeSeat.id, { station: st, temporary: true });
    }
  }

  return LAB_SEATS.map((seat) => {
    const entry = occupied.get(seat.id);
    return {
      seat,
      station: entry?.station ?? null,
      boundMac: seatMacMap[seat.id] ?? null,
      isTemporaryPlacement: entry?.temporary ?? false,
    };
  });
}
