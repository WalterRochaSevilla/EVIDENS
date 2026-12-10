import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ExamType, VlsmGroup } from '../../core/models/system.model';
import { ExamSessionService } from '../../core/services/exam-session.service';
import {
  assignStudentsRandomly,
  generateGeneralToken,
  parseVlsmTxt,
} from '../../core/services/vlsm-parser';

@Component({
  selector: 'app-create-session-form',
  imports: [FormsModule],
  templateUrl: './create-session-form.component.html',
  styleUrl: './create-session-form.component.css',
})
export class CreateSessionFormComponent {
  private readonly sessionService = inject(ExamSessionService);

  protected readonly name = signal<string>('');
  protected readonly type = signal<ExamType>('parcial_1');
  protected readonly durationMinutes = signal<number>(90);
  protected readonly generalToken = signal<string>(generateGeneralToken());
  protected readonly vlsmFileName = signal<string | null>(null);
  protected readonly vlsmGroups = signal<VlsmGroup[]>([]);
  protected readonly rawStudents = signal<string>('');
  protected readonly instructionsFileName = signal<string | null>(null);
  protected readonly topologyFileName = signal<string | null>(null);
  protected readonly errorMsg = signal<string | null>(null);

  protected regenerateToken(): void {
    this.generalToken.set(generateGeneralToken());
  }

  protected onVlsmFileSelected(event: Event): void {
    const file = this.extractFile(event);
    if (!file) {
      return;
    }
    this.vlsmFileName.set(file.name);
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

  protected onStudentsFileSelected(event: Event): void {
    const file = this.extractFile(event);
    if (!file) {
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
    this.errorMsg.set(null);
    this.vlsmGroups.set(assignStudentsRandomly(this.vlsmGroups(), this.rawStudents()));
  }

  protected onInstructionsSelected(event: Event): void {
    const file = this.extractFile(event);
    if (file) {
      this.instructionsFileName.set(file.name);
    }
  }

  protected onTopologySelected(event: Event): void {
    const file = this.extractFile(event);
    this.topologyFileName.set(file ? file.name : null);
  }

  protected clearTopology(): void {
    this.topologyFileName.set(null);
  }

  protected onSubmit(): void {
    if (!this.name().trim()) {
      this.errorMsg.set('Ingrese un nombre para la sesión (ej. 1er Parcial - Semestre I-2027).');
      return;
    }
    if (this.vlsmGroups().length === 0) {
      this.errorMsg.set('Cargue el archivo .txt con los grupos de direccionamiento VLSM.');
      return;
    }
    this.errorMsg.set(null);
    this.sessionService.createSession({
      name: this.name(),
      type: this.type(),
      general_token: this.generalToken(),
      duration_minutes: this.durationMinutes(),
      vlsm_groups: this.vlsmGroups(),
      instructions_file_name: this.instructionsFileName(),
      topology_file_name: this.topologyFileName(),
    });
  }

  private extractFile(event: Event): File | null {
    const input = event.target as HTMLInputElement;
    return input.files && input.files.length > 0 ? input.files[0] : null;
  }
}
