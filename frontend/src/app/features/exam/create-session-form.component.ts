import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ExamType, VlsmGroup } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';
import {
  assignStudentsRandomly,
  buildSessionName,
  generateGeneralToken,
  parseStudentsList,
  parseVlsmTxt,
} from '../../core/services/vlsm-parser';
import { FileDropzoneComponent } from '../../shared/components/file-dropzone.component';
import { FilePreviewModalComponent } from '../../shared/components/file-preview-modal.component';

@Component({
  selector: 'app-create-session-form',
  imports: [FormsModule, FileDropzoneComponent, FilePreviewModalComponent],
  templateUrl: './create-session-form.component.html',
  styleUrl: './create-session-form.component.css',
})
export class CreateSessionFormComponent {
  private readonly sessionService = inject(ExamSessionService);

  protected readonly type = signal<ExamType>('parcial_1');
  protected readonly period = signal<string>(this.suggestAcademicPeriod());
  protected readonly parallel = signal<string>('');
  protected readonly durationMinutes = signal<number>(90);
  protected readonly generalToken = signal<string>(generateGeneralToken());

  protected readonly vlsmFile = signal<File | null>(null);
  protected readonly vlsmGroups = signal<VlsmGroup[]>([]);

  protected readonly studentInputMode = signal<'text' | 'file'>('text');
  protected readonly studentsFile = signal<File | null>(null);
  protected readonly rawStudents = signal<string>('');

  protected readonly instructionsFile = signal<File | null>(null);
  protected readonly topologyFile = signal<File | null>(null);

  protected readonly previewFile = signal<File | null>(null);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly computedSessionName = computed(() =>
    buildSessionName(this.type(), this.period(), this.parallel())
  );
  protected readonly detectedStudents = computed(() => parseStudentsList(this.rawStudents()));

  protected regenerateToken(): void {
    this.generalToken.set(generateGeneralToken());
  }

  protected onVlsmFileChange(file: File | null): void {
    this.vlsmFile.set(file);
    if (!file) {
      this.vlsmGroups.set([]);
      return;
    }
    void file.text().then((content) => {
      const parsed = parseVlsmTxt(content);
      if (parsed.length === 0) {
        this.errorMsg.set('No se encontraron bloques "GRUPO 1", "GRUPO 2", etc. en el archivo.');
        this.vlsmGroups.set([]);
        return;
      }
      this.errorMsg.set(null);
      const withStudents = this.rawStudents().trim()
        ? assignStudentsRandomly(parsed, this.rawStudents())
        : parsed;
      this.vlsmGroups.set(withStudents);
    });
  }

  protected onStudentsFileChange(file: File | null): void {
    this.studentsFile.set(file);
    if (!file) {
      this.rawStudents.set('');
      return;
    }
    void file.text().then((content) => {
      this.rawStudents.set(content.trim());
      if (this.vlsmGroups().length > 0) {
        this.sortearGrupos();
      }
    });
  }

  protected sortearGrupos(): void {
    if (this.vlsmGroups().length === 0) {
      this.errorMsg.set('Primero cargue el archivo .txt de distribución VLSM.');
      return;
    }
    if (this.detectedStudents().length === 0) {
      this.errorMsg.set('Ingrese o cargue al menos un estudiante para sortear los grupos.');
      return;
    }
    this.errorMsg.set(null);
    this.vlsmGroups.set(assignStudentsRandomly(this.vlsmGroups(), this.rawStudents()));
  }

  protected openPreview(file: File): void {
    this.previewFile.set(file);
  }

  protected onSubmit(): void {
    if (!this.period().trim()) {
      this.errorMsg.set('Indique la gestión académica (ej. Semestre I-2027).');
      return;
    }
    if (this.vlsmGroups().length === 0) {
      this.errorMsg.set('Cargue el archivo .txt con los grupos de direccionamiento VLSM.');
      return;
    }
    this.errorMsg.set(null);
    this.sessionService.createSession({
      name: this.computedSessionName(),
      type: this.type(),
      general_token: this.generalToken(),
      duration_minutes: this.durationMinutes(),
      vlsm_groups: this.vlsmGroups(),
      instructions_file_name: this.instructionsFile()?.name ?? null,
      topology_file_name: this.topologyFile()?.name ?? null,
    });
  }

  private suggestAcademicPeriod(): string {
    const now = new Date();
    const sem = now.getMonth() < 6 ? 'I' : 'II';
    return `Semestre ${sem}-${now.getFullYear()}`;
  }
}
