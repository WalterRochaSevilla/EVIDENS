import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../../../environments/environment';
import { ExamSessionService } from './exam-session.service';
import {
  assignStudentsRandomly,
  buildSessionName,
  formatDuration,
  generateGeneralToken,
  parseStudentsList,
  parseVlsmTxt,
} from './vlsm-parser';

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

  it('parses smart student lists from delimiters and JSON without duplicates', () => {
    const fromText = parseStudentsList('Nombre\nVILLAZON, ZUBIETA; GARRON. CASTILLO\n1) CAMACHO\nvillazon');
    expect(fromText).toEqual(['VILLAZON', 'ZUBIETA', 'GARRON', 'CASTILLO', 'CAMACHO']);

    const fromJson = parseStudentsList('[{"nombre":"VARGAS"},{"nombre":"LOZADA"}]');
    expect(fromJson).toEqual(['VARGAS', 'LOZADA']);
  });

  it('builds dynamic exam instance names, formats hours/minutes, and generates R1-XXXXXX tokens', () => {
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);
    const assigned = assignStudentsRandomly(groups, 'VILLAZON, ZUBIETA; GARRON. CASTILLO\nCAMACHO\nVARGAS');
    expect(assigned.map((g) => g.students.length)).toEqual([2, 2, 2]);
    expect(generateGeneralToken()).toMatch(/^R1-[A-Z2-9]{6}$/);

    expect(buildSessionName('parcial', 3, 'Semestre I-2027', 'Par 1')).toBe(
      '3er Parcial - Semestre I-2027 (Par 1)'
    );
    expect(buildSessionName('recuperatorio', 2, 'Semestre I-2027', '')).toBe(
      '2do Recuperatorio - Semestre I-2027'
    );
    expect(buildSessionName('final', 2, 'Semestre I-2027', '')).toBe(
      'Examen Final (2da Instancia) - Semestre I-2027'
    );
    expect(formatDuration(90)).toBe('1 h 30 min');
    expect(formatDuration(120)).toBe('2 horas');
  });

  it('creates an active session via backend API cleanly', () => {
    const service = TestBed.inject(ExamSessionService);
    const httpMock = TestBed.inject(HttpTestingController);
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);

    service.createSession({
      name: '1er Parcial - Semestre I-2027 (Par 1)',
      type: 'parcial',
      general_token: 'R1-7K4M9P',
      duration_minutes: 90,
      vlsm_groups: groups,
      instructions_file_name: 'instrucciones.pdf',
      topology_file_name: null,
    });

    const req = httpMock.expectOne(`${environment.apiUrl}/api/v1/sessions`);
    expect(req.request.method).toBe('POST');
    req.flush({
      id: 1,
      name: '1er Parcial - Semestre I-2027 (Par 1)',
      type: 'parcial',
      general_token: 'R1-7K4M9P',
      duration_minutes: 90,
      started_at: '2026-12-09T20:00:00Z',
      ended_at: null,
      vlsm_groups: groups,
      instructions_file_name: 'instrucciones.pdf',
      topology_file_name: null,
      uses_default_topology: true,
    });

    expect(service.hasActiveSession()).toBe(true);
    expect(service.activeSession()?.uses_default_topology).toBe(true);
    httpMock.verify();
  });

  it('uploads real instructions and topology files right after creating a session', () => {
    const service = TestBed.inject(ExamSessionService);
    const httpMock = TestBed.inject(HttpTestingController);
    const groups = parseVlsmTxt(SAMPLE_VLSM_TXT);
    const instFile = new File(['guia'], 'Evaluacion1.pdf', { type: 'application/pdf' });
    const pktFile = new File(['pkt'], 'base.pkt', { type: 'application/octet-stream' });

    service.createSession(
      {
        name: '1er Parcial - Semestre I-2027',
        type: 'parcial',
        general_token: 'R1-7K4M9P',
        duration_minutes: 90,
        vlsm_groups: groups,
        instructions_file_name: instFile.name,
        topology_file_name: pktFile.name,
      },
      { instructionsFile: instFile, topologyFile: pktFile }
    );

    const createReq = httpMock.expectOne(`${environment.apiUrl}/api/v1/sessions`);
    createReq.flush({
      id: 42,
      name: '1er Parcial - Semestre I-2027',
      type: 'parcial',
      general_token: 'R1-7K4M9P',
      duration_minutes: 90,
      started_at: '2026-12-14T16:00:00Z',
      ended_at: null,
      vlsm_groups: groups,
      instructions_file_name: instFile.name,
      topology_file_name: pktFile.name,
      uses_default_topology: false,
    });

    const uploadReq = httpMock.expectOne(`${environment.apiUrl}/api/v1/sessions/42/files`);
    expect(uploadReq.request.method).toBe('POST');
    expect(uploadReq.request.body instanceof FormData).toBe(true);
    uploadReq.flush({ instructions_file_name: 'Evaluacion1.pdf', topology_file_name: 'base.pkt' });

    expect(service.activeSession()?.uses_default_topology).toBe(false);
    expect(service.activeSession()?.topology_file_name).toBe('base.pkt');
    httpMock.verify();
  });
});
