import {
  DEFAULT_BLOCKED_CATALOG,
  createCustomRule,
  extractBlockedPayload,
} from './blocked-catalog';
import { LAB_SEATS, mapStationsToLabSeats } from './lab-layout';

describe('lab-layout and blocked-catalog', () => {
  it('models exact 30 UCB lab seats (24 fixed, 5 central laptops, 1 teacher desk)', () => {
    expect(LAB_SEATS.length).toBe(30);
    expect(LAB_SEATS.filter((s) => s.zone === 'fija').length).toBe(24);
    expect(LAB_SEATS.filter((s) => s.zone === 'laptop').length).toBe(5);
    expect(LAB_SEATS.filter((s) => s.zone === 'docente').length).toBe(1);
  });

  it('places mapped MAC on its fixed desk and unmapped laptop on central table', () => {
    const stations = [
      {
        token_id: 1,
        station_token: 'AAA111',
        student_name: 'Ana Perez',
        station_mac: 'AA:BB:CC:DD:EE:01',
        vlsm_group: 'GRUPO 1',
        validated_at: '2026-12-10T10:00:00Z',
        enabled_at: null,
      },
      {
        token_id: 2,
        station_token: 'BBB222',
        student_name: 'Luis Gomez',
        station_mac: '11:22:33:44:55:66',
        vlsm_group: 'GRUPO 2',
        validated_at: '2026-12-10T10:01:00Z',
        enabled_at: '2026-12-10T10:02:00Z',
      },
    ];

    const mapped = mapStationsToLabSeats(stations, { 'M3-2': 'AA:BB:CC:DD:EE:01' });
    const fixedSeat = mapped.find((m) => m.seat.id === 'M3-2');
    const centralSeat = mapped.find((m) => m.seat.id === 'C-1');

    expect(fixedSeat?.station?.student_name).toBe('Ana Perez');
    expect(fixedSeat?.isTemporaryPlacement).toBe(false);
    expect(centralSeat?.station?.student_name).toBe('Luis Gomez');
    expect(centralSeat?.isTemporaryPlacement).toBe(true);
  });

  it('includes cloud storage, social networks, and custom teacher rules in blocked payload', () => {
    const custom = createCustomRule('https://chat.qwen.ai/c/123', 'ia');
    expect(custom).not.toBeNull();
    expect(custom?.domains).toEqual(['chat.qwen.ai']);

    const payload = extractBlockedPayload([...DEFAULT_BLOCKED_CATALOG, ...(custom ? [custom] : [])]);
    expect(payload.blocked_domains).toContain('drive.google.com');
    expect(payload.blocked_domains).toContain('mega.nz');
    expect(payload.blocked_domains).toContain('mediafire.com');
    expect(payload.blocked_domains).toContain('facebook.com');
    expect(payload.blocked_domains).toContain('instagram.com');
    expect(payload.blocked_domains).toContain('chat.qwen.ai');
    expect(payload.monitored_keywords).toContain('blackbox');
  });
});
