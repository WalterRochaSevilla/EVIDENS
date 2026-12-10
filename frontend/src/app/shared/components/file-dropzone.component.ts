import { Component, ElementRef, input, output, signal, viewChild } from '@angular/core';

@Component({
  selector: 'app-file-dropzone',
  template: `
    <div class="dz-wrapper">
      <input
        #fileInput
        type="file"
        class="hidden-input"
        [accept]="accept()"
        (change)="onInputChange($event)"
      />

      @if (file(); as current) {
        <div class="file-row">
          <button
            type="button"
            class="file-main"
            (click)="previewRequested.emit(current)"
            title="Abrir vista previa del archivo"
          >
            <span class="ext-badge" [attr.data-ext]="extensionOf(current.name)">
              {{ extensionOf(current.name) }}
            </span>
            <span class="file-meta">
              <strong class="file-name">{{ current.name }}</strong>
              <small class="file-sub">
                {{ formatSize(current.size) }} · Clic para abrir vista previa
              </small>
            </span>
          </button>

          <div class="file-actions">
            <button
              type="button"
              class="ev-btn ev-btn-ghost ev-btn-sm"
              (click)="previewRequested.emit(current)"
            >
              Ver
            </button>
            <button
              type="button"
              class="ev-btn ev-btn-ghost ev-btn-sm"
              (click)="openPicker()"
            >
              Cambiar
            </button>
            <button
              type="button"
              class="ev-btn ev-btn-danger ev-btn-sm"
              (click)="onClear()"
            >
              Quitar
            </button>
          </div>
        </div>
      } @else {
        <div
          class="dropzone"
          [class.dragging]="isDragging()"
          (dragover)="onDragOver($event)"
          (dragleave)="isDragging.set(false)"
          (drop)="onDrop($event)"
        >
          <p class="dz-title">Arrastra el archivo aquí</p>
          <span class="dz-or">o</span>
          <button type="button" class="ev-btn ev-btn-ghost ev-btn-sm dz-btn" (click)="openPicker()">
            ELIGE TU ARCHIVO
          </button>
          <small class="dz-formats">{{ formatsHint() }}</small>
          @if (defaultBadge()) {
            <span class="ev-badge ev-badge-neutral dz-default">{{ defaultBadge() }}</span>
          }
        </div>
      }
    </div>
  `,
  styles: `
    .hidden-input { display: none; }
    .dropzone {
      border: 2px dashed var(--ev-border-strong);
      border-radius: 10px;
      background: var(--ev-surface-alt);
      padding: 1.25rem 1rem;
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      gap: 0.45rem;
      transition: border-color 0.15s ease, background-color 0.15s ease;
    }
    .dropzone.dragging {
      border-color: var(--ev-accent);
      background: var(--ev-accent-soft);
    }
    .dz-title { margin: 0; font-size: 0.92rem; font-weight: 600; color: var(--ev-text); }
    .dz-or { font-size: 0.78rem; color: var(--ev-muted); }
    .dz-btn { letter-spacing: 0.03em; }
    .dz-formats { font-size: 0.75rem; color: var(--ev-muted); font-weight: 400; }
    .dz-default { margin-top: 0.2rem; }
    .file-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      flex-wrap: wrap;
      padding: 0.75rem 0.9rem;
      border: 1px solid var(--ev-accent-border);
      border-radius: 10px;
      background: var(--ev-surface-alt);
    }
    .file-main {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      background: none;
      border: none;
      padding: 0;
      text-align: left;
      cursor: pointer;
      color: inherit;
      flex: 1;
      min-width: 180px;
    }
    .file-main:hover .file-name { color: var(--ev-accent); text-decoration: underline; }
    .ext-badge {
      min-width: 44px;
      height: 36px;
      padding: 0 0.4rem;
      border-radius: 8px;
      background: var(--ev-accent);
      color: #ffffff;
      font-family: Consolas, monospace;
      font-size: 0.72rem;
      font-weight: 700;
      display: grid;
      place-items: center;
      flex-shrink: 0;
    }
    .ext-badge[data-ext='PDF'] { background: #dc2626; }
    .ext-badge[data-ext='DOCX'],
    .ext-badge[data-ext='DOC'] { background: #2563eb; }
    .ext-badge[data-ext='PKT'] { background: #7c3aed; }
    .ext-badge[data-ext='CSV'],
    .ext-badge[data-ext='JSON'] { background: #0d9488; }
    .file-meta { display: flex; flex-direction: column; min-width: 0; }
    .file-name {
      font-size: 0.88rem;
      color: var(--ev-text);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .file-sub { font-size: 0.74rem; color: var(--ev-muted); font-weight: 400; }
    .file-actions { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
  `,
})
export class FileDropzoneComponent {
  readonly accept = input<string>('*/*');
  readonly formatsHint = input<string>('Tipos aceptados: cualquier archivo');
  readonly defaultBadge = input<string | null>(null);
  readonly file = input<File | null>(null);

  readonly fileSelected = output<File | null>();
  readonly previewRequested = output<File>();

  private readonly fileInput = viewChild<ElementRef<HTMLInputElement>>('fileInput');
  protected readonly isDragging = signal<boolean>(false);

  protected openPicker(): void {
    this.fileInput()?.nativeElement.click();
  }

  protected onInputChange(event: Event): void {
    const inputEl = event.target as HTMLInputElement;
    const picked = inputEl.files && inputEl.files.length > 0 ? inputEl.files[0] : null;
    if (picked) {
      this.fileSelected.emit(picked);
    }
    inputEl.value = '';
  }

  protected onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.isDragging.set(true);
  }

  protected onDrop(event: DragEvent): void {
    event.preventDefault();
    this.isDragging.set(false);
    const dropped = event.dataTransfer?.files?.[0] ?? null;
    if (dropped) {
      this.fileSelected.emit(dropped);
    }
  }

  protected onClear(): void {
    this.fileSelected.emit(null);
  }

  protected extensionOf(name: string): string {
    const parts = name.split('.');
    return parts.length > 1 ? parts[parts.length - 1].toUpperCase().slice(0, 4) : 'FILE';
  }

  protected formatSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }
}
