import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../../../environments/environment';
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
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
  });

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

  it('creates an active session via backend API and finishes it cleanly', () => {
    const service = TestBed.inject(ExamSessionService);
    const httpMock = TestBed.inject(HttpTestingController);
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);

    service.createSession({
      name: '1er Parcial - Semestre I-2027 (Par 1)',
      type: 'parcial_1',
      general_token: 'RED1-ABCD',
      duration_minutes: 90,
      vlsm_groups: groups,
      instructions_file_name: 'instrucciones.docx',
      topology_file_name: null,
    });

    const req = httpMock.expectOne(`${environment.apiUrl}/api/v1/sessions`);
    expect(req.request.method).toBe('POST');
    req.flush({
      id: 1,
      name: '1er Parcial - Semestre I-2027 (Par 1)',
      type: 'parcial_1',
      general_token: 'RED1-ABCD',
      duration_minutes: 90,
      started_at: '2026-12-09T20:00:00Z',
      ended_at: null,
      vlsm_groups: groups,
      instructions_file_name: 'instrucciones.docx',
      topology_file_name: null,
      uses_default_topology: true,
    });

    expect(service.hasActiveSession()).toBe(true);
    expect(service.activeSession()?.uses_default_topology).toBe(true);
    httpMock.verify();
  });
});
