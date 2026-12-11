import { Component, computed, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  BlockedRuleItem,
  CATEGORY_LABELS,
  RuleCategory,
  createCustomRule,
} from '../../core/data/blocked-catalog';
import { ServiceLogoComponent } from '../../shared/components/service-logo.component';

type FilterTab = 'all' | RuleCategory;

@Component({
  selector: 'app-domain-blocker-panel',
  imports: [FormsModule, ServiceLogoComponent],
  template: `
    <div class="blocker-wrap">
      <div class="top-bar">
        <div class="tabs" role="tablist" aria-label="Categorías de bloqueo">
          @for (tab of filterTabs; track tab.key) {
            <button
              type="button"
              class="ev-btn ev-btn-sm"
              [class.ev-btn-primary]="activeTab() === tab.key"
              [class.ev-btn-ghost]="activeTab() !== tab.key"
              (click)="activeTab.set(tab.key)"
            >
              {{ tab.label }}
            </button>
          }
        </div>
        <span class="ev-badge ev-badge-ok">{{ activeCount() }} activos</span>
      </div>

      <div class="add-row">
        <input
          class="ev-input"
          name="newRuleInput"
          [ngModel]="newRuleText()"
          (ngModelChange)="newRuleText.set($event)"
          (keydown.enter)="$event.preventDefault(); addCustomRule()"
          placeholder="Agregar dominio o app (ej. poe.com, qwen.ai, cursor.exe)"
        />
        <select
          class="ev-select cat-select"
          name="newRuleCategory"
          [ngModel]="newRuleCategory()"
          (ngModelChange)="newRuleCategory.set($event)"
        >
          <option value="ia">IA Web</option>
          <option value="apps">App / IA Local</option>
          <option value="nube">Nube / Descargas</option>
          <option value="mensajeria">Redes / Mensajería</option>
          <option value="personalizado">Otra app / sitio</option>
        </select>
        <button type="button" class="ev-btn ev-btn-primary ev-btn-sm" (click)="addCustomRule()">
          + Agregar
        </button>
      </div>

      <div class="rules-grid">
        @for (rule of filteredRules(); track rule.id) {
          <div class="rule-card" [class.enabled]="rule.enabled">
            <label class="rule-check">
              <input
                type="checkbox"
                [checked]="rule.enabled"
                (change)="toggleRule(rule.id)"
              />
              <app-service-logo [logoKey]="rule.logoKey" />
              <span class="rule-info">
                <strong>{{ rule.name }}</strong>
                <small>{{ rule.domains[0] || rule.keywords[0] }}</small>
              </span>
            </label>
            @if (rule.custom) {
              <button
                type="button"
                class="ev-btn ev-btn-ghost remove-btn"
                title="Quitar regla personalizada"
                (click)="removeRule(rule.id)"
              >
                ×
              </button>
            }
          </div>
        }
      </div>
    </div>
  `,
  styles: `
    .blocker-wrap { display: flex; flex-direction: column; gap: 0.85rem; }
    .top-bar { display: flex; justify-content: space-between; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
    .tabs { display: flex; gap: 0.35rem; flex-wrap: wrap; }
    .add-row { display: grid; grid-template-columns: minmax(0, 1fr) 165px auto; gap: 0.5rem; align-items: center; }
    .cat-select { font-size: 0.82rem; padding: 0.5rem 0.6rem; }
    .rules-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(205px, 1fr)); gap: 0.55rem; }
    .rule-card {
      display: flex; align-items: center; justify-content: space-between; gap: 0.35rem;
      padding: 0.5rem 0.6rem; border-radius: 7px;
      border: 1px solid var(--ev-border); background: var(--ev-surface-alt);
      transition: border-color 0.15s ease, background-color 0.15s ease;
    }
    .rule-card.enabled { border-color: var(--ev-accent-border); background: var(--ev-surface); }
    .rule-check { display: flex; align-items: center; gap: 0.55rem; cursor: pointer; flex: 1; min-width: 0; }
    .rule-check input { accent-color: var(--ev-accent); cursor: pointer; flex-shrink: 0; }
    .rule-info { display: flex; flex-direction: column; min-width: 0; line-height: 1.2; }
    .rule-info strong { font-size: 0.81rem; color: var(--ev-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .rule-info small { font-size: 0.7rem; color: var(--ev-muted); font-family: var(--ev-font-mono); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .remove-btn { padding: 0.1rem 0.45rem; font-size: 0.9rem; line-height: 1; }
    @media (max-width: 680px) {
      .add-row { grid-template-columns: 1fr; }
    }
  `,
})
export class DomainBlockerPanelComponent {
  readonly rules = input.required<BlockedRuleItem[]>();
  readonly rulesChange = output<BlockedRuleItem[]>();

  protected readonly activeTab = signal<FilterTab>('all');
  protected readonly newRuleText = signal<string>('');
  protected readonly newRuleCategory = signal<RuleCategory>('ia');

  protected readonly filterTabs: readonly { key: FilterTab; label: string }[] = [
    { key: 'all', label: 'Todos' },
    { key: 'ia', label: 'IA Web' },
    { key: 'apps', label: 'Apps y IA Local' },
    { key: 'nube', label: 'Nube / Archivos' },
    { key: 'mensajeria', label: 'Redes / Chat' },
    { key: 'tecnico', label: 'Código' },
  ];

  protected readonly categoryLabels = CATEGORY_LABELS;

  protected readonly activeCount = computed(
    () => this.rules().filter((item) => item.enabled).length
  );

  protected readonly filteredRules = computed(() => {
    const tab = this.activeTab();
    if (tab === 'all') return this.rules();
    return this.rules().filter((item) => item.category === tab || (tab === 'ia' && item.category === 'personalizado'));
  });

  protected toggleRule(id: string): void {
    this.rulesChange.emit(
      this.rules().map((item) => (item.id === id ? { ...item, enabled: !item.enabled } : item))
    );
  }

  protected addCustomRule(): void {
    const created = createCustomRule(this.newRuleText(), this.newRuleCategory());
    if (!created) return;
    this.rulesChange.emit([created, ...this.rules()]);
    this.newRuleText.set('');
  }

  protected removeRule(id: string): void {
    this.rulesChange.emit(this.rules().filter((item) => item.id !== id));
  }
}
