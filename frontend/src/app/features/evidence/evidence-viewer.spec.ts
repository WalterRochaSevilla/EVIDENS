import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { environment } from '../../../environments/environment';
import { EvidenceViewerComponent } from './evidence-viewer.component';

const MOCK_GROUPS = [
  {
    session_id: 1,
    session_name: '1er Parcial - Semestre II-2026',
    is_active: true,
    started_at: '2026-12-14T15:00:00Z',
    ended_at: null,
    evidences: [
      {
        id: 10,
        token_id: 1,
        session_id: 1,
        session_name: '1er Parcial - Semestre II-2026',
        student_name: 'Rocha Walter',
        vlsm_group: 'GRUPO 1',
        station_mac: 'AA:BB:CC:DD:EE:FF',
        uploaded_at: '2026-12-14T16:10:00Z',
        estado_sesion: 'FINALIZADO',
        sha256: 'abc123def456',
        total_commands: 2,
        total_alerts: 1,
        devices_count: 1,
        has_zip: true,
        has_pkt: true,
        has_video: true,
        clips: [],
        keylog: {
          dispositivos: { Router0: ['enable', 'configure terminal'] },
          cronologia: [
            {
              tipo: 'alerta',
              hora: '16:05:00',
              motivo: 'GEMINI',
              proceso: 'brave.exe',
              ventana: 'Gemini',
              clip: 'clip_GEMINI_160500.mp4',
              detalle: 'Regla MODO_IA: «haz un vlsm»',
            },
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
      },
      {
        id: 11,
        token_id: 2,
        session_id: 1,
        session_name: '1er Parcial - Semestre II-2026',
        student_name: 'Carranza Luis',
        vlsm_group: 'GRUPO 2',
        station_mac: '11:22:33:44:55:66',
        uploaded_at: '2026-12-14T16:12:00Z',
        estado_sesion: 'FINALIZADO',
        sha256: 'fff999',
        total_commands: 1,
        total_alerts: 0,
        devices_count: 1,
        has_zip: true,
        has_pkt: true,
        has_video: false,
        clips: [],
        keylog: { dispositivos: { Switch0: ['enable'] }, cronologia: [] },
      },
    ],
  },
];

describe('EvidenceViewerComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EvidenceViewerComponent],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('renders video player with chapters, clipboard alert, 4 downloads, and search/alert filters', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(EvidenceViewerComponent);
    fixture.detectChanges();

    const req = httpMock.expectOne(`${environment.apiUrl}/api/v1/evidence`);
    req.flush(MOCK_GROUPS);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('video.incident-video')).not.toBeNull();
    expect(el.querySelector('.chapter-btn')?.textContent).toContain('00:05');
    expect(el.querySelector('.clip-suspect')?.textContent).toContain('ORIGEN_EXTERNO_SOSPECHOSO');

    // Al hacer clic en la alerta se despliega su detalle exacto y posiciona el video en 5.5 s
    const videoEl = el.querySelector('video.incident-video') as HTMLVideoElement;
    const alertRowBtn = el.querySelector('.alert-row-btn') as HTMLButtonElement;
    alertRowBtn.click();
    fixture.detectChanges();
    expect(el.querySelector('.alert-detail-panel')?.textContent).toContain('Regla MODO_IA');
    expect(videoEl.currentTime).toBe(5.5);

    const links = Array.from(el.querySelectorAll('.dl-actions a')).map((a) => a.getAttribute('href') ?? '');
    expect(links.some((h) => h.endsWith('/10/download/zip'))).toBe(true);
    expect(links.some((h) => h.endsWith('/10/download/pkt'))).toBe(true);
    expect(links.some((h) => h.endsWith('/10/download/json'))).toBe(true);
    expect(links.some((h) => h.endsWith('/10/download/txt'))).toBe(true);

    // Filtro "Con alertas" deja solo a Rocha Walter
    const alertBtn = Array.from(el.querySelectorAll('.filter-tabs button')).find((b) =>
      b.textContent?.includes('Con alertas')
    ) as HTMLButtonElement;
    alertBtn.click();
    fixture.detectChanges();
    expect(el.querySelectorAll('.student-btn').length).toBe(1);
    httpMock.verify();
  });
});
