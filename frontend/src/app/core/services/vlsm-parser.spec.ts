import { TestBed } from '@angular/core/testing';

import { ExamSessionService } from './exam-session.service';
import { assignStudentsRandomly, generateGeneralToken, parseVlsmTxt } from './vlsm-parser';

const SAMPLE_VLSM_TXT = `GRUPO 1
IP privada Clase A: LABORATORIO, VENTAS y enlaces seriales.
LABORATORIO: 58 hosts.
vlan 20

GRUPO 2
IP privada Clase A: OFICINA, CONTABILIDAD y enlaces seriales.
LABORATORIO: 55 hosts.
vlan 25

GRUPO 3
IP privada Clase A: SECRETARÍA, GERENCIA y VENTAS.
vlan 30`;

describe('vlsm-parser and ExamSessionService', () => {
  it('parses GRUPO blocks from teacher VLSM txt', () => {
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);
    expect(groups.length).toBe(3);
    expect(groups.map((g) => g.name)).toEqual(['GRUPO 1', 'GRUPO 2', 'GRUPO 3']);
    expect(groups[0].content).toContain('LABORATORIO: 58 hosts.');
  });

  it('distributes students evenly across parsed VLSM groups', () => {
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);
    const assigned = assignStudentsRandomly(
      groups,
      'VILLAZON\nZUBIETA\nGARRON\nCASTILLO\nCAMACHO\nVARGAS'
    );
    expect(assigned.map((g) => g.students.length)).toEqual([2, 2, 2]);
    expect(generateGeneralToken()).toMatch(/^RED1-[A-Z2-9]{4}$/);
  });

  it('enforces only one active session at a time and tracks custom vs default topology', () => {
    const service = TestBed.inject(ExamSessionService);
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);

    const createdFirst = service.createSession({
      name: '1er Parcial - Semestre I-2027 (Par 1)',
      type: 'parcial_1',
      generalToken: 'RED1-ABCD',
      durationMinutes: 90,
      vlsmGroups: groups,
      instructionsFileName: 'instrucciones.docx',
      topologyFileName: null,
    });
    expect(createdFirst).toBe(true);
    expect(service.activeSession()?.usesDefaultTopology).toBe(true);

    // No se puede crear una segunda sesión mientras haya una activa
    const createdSecond = service.createSession({
      name: 'Otra sesión',
      type: 'parcial_2',
      generalToken: 'RED1-EFGH',
      durationMinutes: 60,
      vlsmGroups: groups,
      instructionsFileName: null,
      topologyFileName: 'base.pkt',
    });
    expect(createdSecond).toBe(false);

    service.finishActiveSession();
    expect(service.hasActiveSession()).toBe(false);
    expect(service.finishedSessions().length).toBe(1);
  });
});
