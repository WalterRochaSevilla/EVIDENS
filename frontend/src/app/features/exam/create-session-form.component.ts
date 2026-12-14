import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  BlockedRuleItem,
  DEFAULT_BLOCKED_CATALOG,
  extractBlockedPayload,
} from '../../core/data/blocked-catalog';
import { ExamType, VlsmGroup } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';
import {
  assignStudentsRandomly,
  buildSessionName,
  formatDuration,
  generateGeneralToken,
  parseStudentsList,
  parseVlsmTxt,
} from '../../core/services/vlsm-parser';
import { FileDropzoneComponent } from '../../shared/components/file-dropzone.component';
import { FilePreviewModalComponent } from '../../shared/components/file-preview-modal.component';
import { DomainBlockerPanelComponent } from './domain-blocker-panel.component';

const CUSTOM_RULES_KEY = 'evidens_custom_blocked_rules';

@Component({
  selector: 'app-create-session-form',
  imports: [FormsModule, FileDropzoneComponent, FilePreviewModalComponent, DomainBlockerPanelComponent],
  templateUrl: './create-session-form.component.html',
  styleUrl: './create-session-form.component.css',
})
export class CreateSessionFormComponent {
  private readonly sessionService = inject(ExamSessionService);

  protected readonly hourOptions: readonly number[] = [0, 1, 2, 3, 4];
  protected readonly minuteOptions: readonly number[] = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55];

  protected readonly type = signal<ExamType>('parcial');
  protected readonly instanceNumber = signal<number>(1);
  protected readonly period = signal<string>(this.suggestAcademicPeriod());
  protected readonly parallel = signal<string>('');
  protected readonly durationHours = signal<number>(1);
  protected readonly durationMinutes = signal<number>(30);
  protected readonly generalToken = signal<string>(generateGeneralToken());

  protected readonly vlsmFile = signal<File | null>(null);
  protected readonly vlsmGroups = signal<VlsmGroup[]>([]);
  protected readonly blockedRules = signal<BlockedRuleItem[]>(this.loadInitialRules());

  protected readonly studentInputMode = signal<'text' | 'file'>('text');
  protected readonly studentsFile = signal<File | null>(null);
  protected readonly rawStudents = signal<string>('');

  protected readonly instructionsFile = signal<File | null>(null);
  protected readonly topologyFile = signal<File | null>(null);

  protected readonly previewFile = signal<File | null>(null);
  protected readonly showBlankTopologyConfirm = signal<boolean>(false);
  protected readonly errorMsg = signal<string | null>(null);

  protected readonly totalDurationMinutes = computed(
    () => this.durationHours() * 60 + this.durationMinutes()
  );
  protected readonly formattedDuration = computed(() =>
    formatDuration(this.totalDurationMinutes())
  );
  protected readonly instanceLabel = computed(() => {
    if (this.type() === 'parcial') return 'Número de parcial';
    if (this.type() === 'recuperatorio') return 'Número de recuperatorio';
    return 'Instancia';
  });
  protected readonly computedSessionName = computed(() =>
    buildSessionName(this.type(), this.instanceNumber(), this.period(), this.parallel())
  );
  protected readonly detectedStudents = computed(() => parseStudentsList(this.rawStudents()));

  protected setPresetDuration(hours: number, minutes: number): void {
    this.durationHours.set(hours);
    this.durationMinutes.set(minutes);
  }

  protected regenerateToken(): void {
    this.generalToken.set(generateGeneralToken());
  }

  protected onRulesChange(updated: BlockedRuleItem[]): void {
    this.blockedRules.set(updated);
    try {
      const customOnly = updated.filter((r) => r.custom);
      localStorage.setItem(CUSTOM_RULES_KEY, JSON.stringify(customOnly));
    } catch {
      // Ignorar si almacenamiento local no está disponible
    }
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
    if (this.totalDurationMinutes() < 15 || this.totalDurationMinutes() > 240) {
      this.errorMsg.set('La duración debe estar entre 15 minutos y 4 horas.');
      return;
    }
    if (this.vlsmGroups().length === 0) {
      this.errorMsg.set('Cargue el archivo .txt con los grupos de direccionamiento VLSM.');
      return;
    }
    if (!this.instructionsFile()) {
      this.errorMsg.set(
        'Faltan las instrucciones del examen. Adjunte un archivo (.pdf, .docx, .doc o .txt) antes de iniciar.'
      );
      return;
    }
    this.errorMsg.set(null);
    if (!this.topologyFile()) {
      this.showBlankTopologyConfirm.set(true);
      return;
    }
    this.submitSessionNow();
  }

  protected confirmBlankTopologyAndStart(): void {
    this.showBlankTopologyConfirm.set(false);
    this.submitSessionNow();
  }

  private submitSessionNow(): void {
    let gruposFinales = this.vlsmGroups();
    const totalAsignados = gruposFinales.reduce((acc, g) => acc + g.students.length, 0);
    if (this.detectedStudents().length > 0 && totalAsignados !== this.detectedStudents().length) {
      gruposFinales = assignStudentsRandomly(gruposFinales, this.rawStudents());
      this.vlsmGroups.set(gruposFinales);
    }

    const { blocked_domains, monitored_keywords } = extractBlockedPayload(this.blockedRules());
    this.sessionService.createSession(
      {
        name: this.computedSessionName(),
        type: this.type(),
        general_token: this.generalToken(),
        duration_minutes: this.totalDurationMinutes(),
        vlsm_groups: gruposFinales,
        instructions_file_name: this.instructionsFile()?.name ?? null,
        topology_file_name: this.topologyFile()?.name ?? null,
        blocked_domains,
        monitored_keywords,
      },
      {
        instructionsFile: this.instructionsFile(),
        topologyFile: this.topologyFile(),
      }
    );
  }

  private loadInitialRules(): BlockedRuleItem[] {
    const defaults = DEFAULT_BLOCKED_CATALOG.map((item) => ({ ...item }));
    try {
      const raw = localStorage.getItem(CUSTOM_RULES_KEY);
      if (!raw) return defaults;
      const custom = JSON.parse(raw) as BlockedRuleItem[];
      return Array.isArray(custom) ? [...custom, ...defaults] : defaults;
    } catch {
      return defaults;
    }
  }

  private suggestAcademicPeriod(): string {
    const now = new Date();
    const sem = now.getMonth() < 6 ? 'I' : 'II';
    return `Semestre ${sem}-${now.getFullYear()}`;
  }
}
