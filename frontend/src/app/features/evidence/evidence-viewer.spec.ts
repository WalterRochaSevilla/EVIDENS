import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { environment } from '../../../environments/environment';
import { EvidenceViewerComponent } from './evidence-viewer.component';

function buildStudentEvidence(id: number, overrides: Record<string, unknown> = {}) {
  return {
    id,
    token_id: id,
    session_id: 1,
    session_name: '1er Parcial - Semestre II-2026',
    student_name: `Estudiante ${id}`,
    vlsm_group: 'GRUPO 1',
    station_mac: 'AA:BB:CC:DD:EE:FF',
    uploaded_at: '2026-12-14T16:10:00Z',
    estado_sesion: 'FINALIZADO',
    sha256: `hash_${id}`,
    total_commands: 2,
    total_alerts: 0,
    devices_count: 1,
    has_zip: true,
    has_pkt: true,
    has_video: false,
    annulment_reason: '',
    observations: [],
    clips: [],
    keylog: { dispositivos: { Router0: ['enable', 'configure terminal'] }, cronologia: [] },
    ...overrides,
  };
}

const MOCK_GROUPS = [
  {
    session_id: 1,
    session_name: '1er Parcial - Semestre II-2026',
    exam_type: 'parcial',
    is_active: true,
    started_at: '2026-12-14T15:00:00Z',
    ended_at: null,
    evidences: [
      buildStudentEvidence(10, {
        student_name: 'Rocha Walter',
        total_alerts: 7,
        devices_count: 4,
        total_commands: 35,
        has_video: true,
        estado_sesion: 'ANULADO_POR_DOCENTE',
        annulment_reason: 'Habló con compañero durante el examen',
        observations: [{ hora: '16:02:00', texto: '5 ptos menos', docente: 'Mgr. Redes' }],
        keylog: {
          dispositivos: {
            Router0: Array.from({ length: 35 }, (_, i) => `cmd_${i + 1}`),
            Router1: ['enable'],
            Switch0: ['enable'],
            Switch1: ['enable'],
          },
          cronologia: [
            { tipo: 'alerta', hora: '16:05:00', motivo: 'GEMINI', proceso: 'brave.exe', ventana: 'Gemini', clip: 'clip_GEMINI_160500.mp4', detalle: 'Regla MODO_IA: «haz un vlsm»' },
            { tipo: 'alerta', hora: '16:06:00', motivo: 'USB_CONECTADO', proceso: 'explorer.exe', ventana: 'D:\\', clip: 'sin_clip', detalle: 'USB D:\\' },
            { tipo: 'alerta', hora: '16:07:00', motivo: 'GEMINI', proceso: 'brave.exe', ventana: 'Gemini', clip: 'sin_clip', detalle: '2' },
            { tipo: 'alerta', hora: '16:08:00', motivo: 'GEMINI', proceso: 'brave.exe', ventana: 'Gemini', clip: 'sin_clip', detalle: '3' },
            { tipo: 'alerta', hora: '16:09:00', motivo: 'GEMINI', proceso: 'brave.exe', ventana: 'Gemini', clip: 'sin_clip', detalle: '4' },
            { tipo: 'alerta', hora: '16:10:00', motivo: 'GEMINI', proceso: 'brave.exe', ventana: 'Gemini', clip: 'sin_clip', detalle: '5' },
            { tipo: 'alerta', hora: '16:11:00', motivo: 'GEMINI', proceso: 'brave.exe', ventana: 'Gemini', clip: 'sin_clip', detalle: '6' },
          ],
          portapapeles: [
            { accion: '[CTRL+V]', ventana: 'Router0', clasificacion: 'ORIGEN_EXTERNO_SOSPECHOSO', origen: 'brave.exe', contenido: 'ip add 10.0.0.1' },
          ],
          video: {
            archivo: 'resumen_incidentes.mp4',
            capitulos: [
              { marca_tiempo: '00:05', inicio_seg: 5.5, hora_real: '16:05:00', motivo: 'GEMINI', clip_origen: 'clip_GEMINI_160500.mp4' },
            ],
          },
        },
      }),
      ...Array.from({ length: 9 }, (_, i) => buildStudentEvidence(20 + i)),
    ],
  },
  {
    session_id: 2,
    session_name: 'Examen Final - Semestre II-2026',
    exam_type: 'final',
    is_active: false,
    started_at: '2026-12-10T15:00:00Z',
    ended_at: '2026-12-10T17:00:00Z',
    evidences: [buildStudentEvidence(50, { session_id: 2, session_name: 'Examen Final - Semestre II-2026', student_name: 'Carranza Luis' })],
  },
];

describe('EvidenceViewerComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EvidenceViewerComponent],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('renders video jump, annulment banner, observations, folder filter, and prudent pagination', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(EvidenceViewerComponent);
    fixture.detectChanges();

    const req = httpMock.expectOne(`${environment.apiUrl}/api/v1/evidence`);
    req.flush(MOCK_GROUPS);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('video.incident-video')).not.toBeNull();
    expect(el.querySelector('.annul-banner')?.textContent).toContain('Habló con compañero');
    expect(el.querySelector('.obs-items')?.textContent).toContain('5 ptos menos');
    expect(el.querySelector('.clip-suspect')?.textContent).toContain('ORIGEN_EXTERNO_SOSPECHOSO');

    // Paginación de estudiantes (8 por página de 10 en Parcial 1)
    expect(el.querySelectorAll('.student-btn').length).toBe(8);
    expect(el.textContent).toContain('1–8 de 10');

    // Paginación de alertas (5 por página de 7) + salto en video al hacer clic
    expect(el.querySelectorAll('.alerts-list li').length).toBe(5);
    const videoEl = el.querySelector('video.incident-video') as HTMLVideoElement;
    (el.querySelector('.alert-row-btn') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(el.querySelector('.alert-detail-panel')?.textContent).toContain('Regla MODO_IA');
    expect(videoEl.currentTime).toBe(5.5);

    // Paginación de dispositivos (3 por página de 4) y comandos (30 por página de 35)
    expect(el.querySelectorAll('.dev-card').length).toBe(3);
    expect(el.textContent).toContain('Comandos 1–30 de 35');

    // Filtro de carpeta "Finales" muestra únicamente la sesión Final
    const finalesBtn = Array.from(el.querySelectorAll('.folder-tabs button')).find((b) =>
      b.textContent?.includes('Finales')
    ) as HTMLButtonElement;
    finalesBtn.click();
    fixture.detectChanges();
    expect(el.querySelectorAll('.session-group').length).toBe(1);
    expect(el.textContent).toContain('Examen Final - Semestre II-2026');
    httpMock.verify();
  });
});
