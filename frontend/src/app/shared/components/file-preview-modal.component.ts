import { Component, OnDestroy, effect, inject, input, output, signal } from '@angular/core';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';

@Component({
  selector: 'app-file-preview-modal',
  template: `
    @if (file(); as current) {
      <div
        class="modal-backdrop"
        (click)="closed.emit()"
        (keydown.escape)="closed.emit()"
        tabindex="-1"
        role="dialog"
        aria-modal="true"
      >
        <section
          class="ev-card modal-box"
          (click)="$event.stopPropagation()"
          (keydown)="$event.stopPropagation()"
        >
          <header class="modal-head">
            <div class="head-meta">
              <h3>{{ current.name }}</h3>
              <small class="muted">{{ formatSize(current.size) }} · Vista previa</small>
            </div>
            <div class="head-actions">
              @if (downloadUrl()) {
                <a
                  [href]="downloadUrl()"
                  [download]="current.name"
                  class="ev-btn ev-btn-ghost ev-btn-sm"
                >
                  Descargar
                </a>
              }
              <button type="button" class="ev-btn ev-btn-primary ev-btn-sm" (click)="closed.emit()">
                Cerrar
              </button>
            </div>
          </header>

          <div class="modal-body">
            @if (mode() === 'text') {
              <pre class="text-view">{{ textContent() }}</pre>
            } @else if (mode() === 'pdf' && safePdfUrl()) {
              <iframe
                class="pdf-frame"
                [src]="safePdfUrl()"
                title="Vista previa del documento PDF"
              ></iframe>
            } @else if (mode() === 'docx') {
              @if (docxLoading()) {
                <div class="binary-info">
                  <p class="muted">Renderizando documento .docx...</p>
                </div>
              } @else if (safeDocxUrl()) {
                <iframe
                  class="pdf-frame"
                  sandbox=""
                  [src]="safeDocxUrl()"
                  title="Vista previa del documento Word (.docx)"
                ></iframe>
              }
            } @else {
              <div class="binary-info">
                <p><strong>Archivo cargado correctamente: {{ current.name }}</strong></p>
                <p class="muted">{{ binaryNote() }}</p>
              </div>
            }
          </div>
        </section>
      </div>
    }
  `,
  styles: `
    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 80;
      background: rgba(15, 23, 42, 0.6);
      display: grid;
      place-items: center;
      padding: 1.25rem;
    }
    .modal-box {
      width: 100%;
      max-width: 820px;
      max-height: 85vh;
      display: flex;
      flex-direction: column;
      gap: 1rem;
      padding: 1.25rem;
    }
    .modal-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      flex-wrap: wrap;
      border-bottom: 1px solid var(--ev-border);
      padding-bottom: 0.75rem;
    }
    .head-meta { min-width: 0; }
    h3 {
      margin: 0;
      font-size: 1rem;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .muted { color: var(--ev-muted); font-size: 0.8rem; }
    .head-actions { display: flex; gap: 0.5rem; }
    .modal-body { flex: 1; overflow: auto; min-height: 220px; }
    .text-view {
      margin: 0;
      padding: 1rem;
      border-radius: 8px;
      background: var(--ev-surface-alt);
      border: 1px solid var(--ev-border);
      font-family: var(--ev-font-mono);
      font-size: 0.82rem;
      line-height: 1.5;
      white-space: pre-wrap;
      word-break: break-word;
      color: var(--ev-text);
    }
    .pdf-frame {
      width: 100%;
      height: 62vh;
      border: 1px solid var(--ev-border);
      border-radius: 8px;
      background: #ffffff;
    }
    .binary-info {
      padding: 2rem 1.25rem;
      text-align: center;
      background: var(--ev-surface-alt);
      border-radius: 8px;
      border: 1px solid var(--ev-border);
    }
  `,
})
export class FilePreviewModalComponent implements OnDestroy {
  private readonly sanitizer = inject(DomSanitizer);
  private activeObjectUrl: string | null = null;
  private activeDocxUrl: string | null = null;

  readonly file = input<File | null>(null);
  readonly closed = output<void>();

  protected readonly mode = signal<'text' | 'pdf' | 'docx' | 'binary'>('text');
  protected readonly textContent = signal<string>('');
  protected readonly docxLoading = signal<boolean>(false);
  protected readonly safePdfUrl = signal<SafeResourceUrl | null>(null);
  protected readonly safeDocxUrl = signal<SafeResourceUrl | null>(null);
  protected readonly downloadUrl = signal<SafeResourceUrl | null>(null);
  protected readonly binaryNote = signal<string>('');

  constructor() {
    effect((onCleanup) => {
      const current = this.file();
      this.revokeCurrentUrl();
      if (!current) {
        this.textContent.set('');
        return;
      }
      this.loadPreview(current);
      onCleanup(() => this.revokeCurrentUrl());
    });
  }

  ngOnDestroy(): void {
    this.revokeCurrentUrl();
  }

  protected formatSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  private loadPreview(file: File): void {
    const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
    const objectUrl = URL.createObjectURL(file);
    this.activeObjectUrl = objectUrl;
    this.downloadUrl.set(this.sanitizer.bypassSecurityTrustUrl(objectUrl));

    if (ext === 'pdf') {
      this.mode.set('pdf');
      this.safePdfUrl.set(this.sanitizer.bypassSecurityTrustResourceUrl(objectUrl));
      return;
    }
    if (ext === 'docx') {
      this.mode.set('docx');
      void this.renderDocxPreview(file);
      return;
    }
    if (['txt', 'csv', 'json', 'tsv'].includes(ext)) {
      this.mode.set('text');
      this.textContent.set('Cargando contenido...');
      void file.text().then((raw) => this.textContent.set(this.formatText(raw, ext)));
      return;
    }
    this.mode.set('binary');
    this.binaryNote.set(
      ext === 'pkt'
        ? 'Archivo binario de Cisco Packet Tracer. Se abrirá automáticamente en las estaciones al habilitar el examen.'
        : 'El formato binario antiguo (.doc) requiere descarga para abrirse en Microsoft Word. Para vista previa directa, suba las instrucciones en .docx o .pdf.'
    );
  }

  private async renderDocxPreview(file: File): Promise<void> {
    this.docxLoading.set(true);
    try {
      const mammoth = await import('mammoth');
      const arrayBuffer = await file.arrayBuffer();
      const result = await mammoth.convertToHtml({ arrayBuffer });
      const htmlDoc = this.wrapDocxHtml(result.value);
      const blobUrl = URL.createObjectURL(new Blob([htmlDoc], { type: 'text/html;charset=utf-8' }));
      if (this.activeDocxUrl) URL.revokeObjectURL(this.activeDocxUrl);
      this.activeDocxUrl = blobUrl;
      this.safeDocxUrl.set(this.sanitizer.bypassSecurityTrustResourceUrl(blobUrl));
    } catch {
      this.mode.set('binary');
      this.binaryNote.set('No se pudo renderizar la vista previa de este .docx. Puede descargarlo para revisarlo.');
    } finally {
      this.docxLoading.set(false);
    }
  }

  private wrapDocxHtml(bodyHtml: string): string {
    return `<!doctype html><html lang="es"><head><meta charset="utf-8"><style>
      body{font-family:'Segoe UI',system-ui,sans-serif;margin:20px 26px;color:#1e293b;line-height:1.55;font-size:14px}
      h1,h2,h3{color:#0f172a;margin-top:1.1em}img{max-width:100%;height:auto;border-radius:4px}
      table{border-collapse:collapse;width:100%;margin:10px 0}th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:left}
      th{background:#f1f5f9}
    </style></head><body>${bodyHtml}</body></html>`;
  }

  private formatText(raw: string, ext: string): string {
    if (ext !== 'json') return raw;
    try {
      return JSON.stringify(JSON.parse(raw), null, 2);
    } catch {
      return raw;
    }
  }

  private revokeCurrentUrl(): void {
    if (this.activeObjectUrl) {
      URL.revokeObjectURL(this.activeObjectUrl);
      this.activeObjectUrl = null;
    }
    if (this.activeDocxUrl) {
      URL.revokeObjectURL(this.activeDocxUrl);
      this.activeDocxUrl = null;
    }
    this.downloadUrl.set(null);
    this.safePdfUrl.set(null);
    this.safeDocxUrl.set(null);
    this.docxLoading.set(false);
  }
}
