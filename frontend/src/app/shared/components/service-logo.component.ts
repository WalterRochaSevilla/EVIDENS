import { Component, input } from '@angular/core';

@Component({
  selector: 'app-service-logo',
  template: `
    <span class="logo-wrap" [attr.data-key]="logoKey()" aria-hidden="true">
      @switch (logoKey()) {
        @case ('chatgpt') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="12" cy="12" r="4" /><path d="M12 3a5 5 0 0 1 4.33 2.5M20.5 9a5 5 0 0 1 0 6M16.33 18.5A5 5 0 0 1 12 21M7.67 18.5A5 5 0 0 1 3.5 15M3.5 9a5 5 0 0 1 4.17-3.5" />
          </svg>
        }
        @case ('gemini') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor">
            <path d="M12 2c.6 5.2 4.8 9.4 10 10-5.2.6-9.4 4.8-10 10-.6-5.2-4.8-9.4-10-10 5.2-.6 9.4-4.8 10-10z" />
          </svg>
        }
        @case ('deepseek') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 13c2-5 7-7 12-5 3 1 5 3 6 6-3 3-8 4-13 3-3-.6-4.5-2-5-4z" /><circle cx="15" cy="11" r="1" fill="currentColor" />
          </svg>
        }
        @case ('claude') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6L5.6 18.4" />
          </svg>
        }
        @case ('blackbox') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="4" y="4" width="16" height="16" rx="3" /><path d="M9 9h6v6H9z" fill="currentColor" />
          </svg>
        }
        @case ('antigravity') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.1">
            <path d="M5 19L12 4l7 15" /><path d="M7.5 14.5c2.8-1.5 6.2-1.5 9 0" />
          </svg>
        }
        @case ('perplexity') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9">
            <path d="M12 3v18M5 8l7 4 7-4M5 16l7-4 7 4M6 4v6M18 4v6" />
          </svg>
        }
        @case ('copilot') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 13a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-2z" /><path d="M9 12v2M15 12v2" />
          </svg>
        }
        @case ('grok') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2">
            <path d="M4 20L20 4M9 5h10v10" />
          </svg>
        }
        @case ('gdrive') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M8.5 4h7L21 14l-3.5 6h-11L3 14 8.5 4z" /><path d="M8.5 4L14 14H3M15.5 4L10 14l7.5 6" />
          </svg>
        }
        @case ('mega') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2">
            <path d="M5 18V6l7 7 7-7v12" />
          </svg>
        }
        @case ('mediafire') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 3c4 4 6 7 6 10a6 6 0 1 1-12 0c0-3 2-6 6-10z" />
          </svg>
        }
        @case ('onedrive') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M7 18h11a4 4 0 0 0 .5-7.9A5.5 5.5 0 0 0 8 9.2 4.5 4.5 0 0 0 7 18z" />
          </svg>
        }
        @case ('dropbox') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9">
            <path d="M7 4l5 3.5L7 11 2 7.5 7 4zM17 4l5 3.5L17 11l-5-3.5L17 4zM7 13l5 3.5L7 20l-5-3.5L7 13zM17 13l5 3.5L17 20l-5-3.5L17 13z" />
          </svg>
        }
        @case ('wetransfer') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.1">
            <path d="M3 8l3 9 3.5-6 3.5 6 3-9M17 8h5M19.5 8v9" />
          </svg>
        }
        @case ('whatsapp') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M20 11.5a8 8 0 0 1-11.7 7.1L4 20l1.4-4.1A8 8 0 1 1 20 11.5z" />
          </svg>
        }
        @case ('telegram') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 4L3 11l6 2.5L18 7l-6.5 8.5V20l3.5-3 4 2 2-15z" />
          </svg>
        }
        @case ('discord') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9">
            <path d="M7 7c3-1 7-1 10 0l2 9c-2 2-4 2.5-6 2.5h-2c-2 0-4-.5-6-2.5L7 7z" /><circle cx="9.5" cy="12.5" r="1" fill="currentColor" /><circle cx="14.5" cy="12.5" r="1" fill="currentColor" />
          </svg>
        }
        @case ('facebook') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2">
            <path d="M15 4h-2.5A3.5 3.5 0 0 0 9 7.5V20M6.5 11.5H15" />
          </svg>
        }
        @case ('instagram') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="4" y="4" width="16" height="16" rx="4.5" /><circle cx="12" cy="12" r="3.5" /><circle cx="17" cy="7" r=".8" fill="currentColor" />
          </svg>
        }
        @case ('github') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9">
            <path d="M9 19c-4 1.2-4-2-5.5-2.5M15 21v-3.5a3 3 0 0 0-.9-2.3c3-.3 6.1-1.5 6.1-6.7a5.2 5.2 0 0 0-1.4-3.6 4.8 4.8 0 0 0-.1-3.5s-1.1-.4-3.7 1.4a12.7 12.7 0 0 0-6.8 0C5.6 1 4.5 1.4 4.5 1.4a4.8 4.8 0 0 0-.1 3.5A5.2 5.2 0 0 0 3 8.5c0 5.2 3.1 6.4 6.1 6.7a3 3 0 0 0-.9 2.3V21" />
          </svg>
        }
        @case ('stackoverflow') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M5 14v5h14v-5M8 16h8M8.5 12.5l7.5 1.6M10 9l7 3.2M12.5 5.5l5.5 4.8" />
          </svg>
        }
        @case ('ollama') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="6" y="7" width="12" height="12" rx="4" /><path d="M9 7V4M15 7V4M10 13h.01M14 13h.01" />
          </svg>
        }
        @case ('lmstudio') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="4" y="4" width="16" height="16" rx="3" /><path d="M9 9v6h6" />
          </svg>
        }
        @case ('vscode') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M16 4l5 2.5v11L16 20l-9-8 9-8zM7 12l-4 3.5V8.5L7 12z" />
          </svg>
        }
        @case ('notepad') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="5" y="3" width="14" height="18" rx="2" /><path d="M9 8h6M9 12h6M9 16h4" />
          </svg>
        }
        @case ('terminal') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="5" width="18" height="14" rx="2" /><path d="M7 10l3 2.5L7 15M12 15h5" />
          </svg>
        }
        @case ('remote') {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8M12 16v4" />
          </svg>
        }
        @default {
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18" />
          </svg>
        }
      }
    </span>
  `,
  styles: `
    .logo-wrap {
      width: 30px;
      height: 30px;
      border-radius: 7px;
      display: grid;
      place-items: center;
      flex-shrink: 0;
      color: #ffffff;
      background: #334155;
    }
    .logo-wrap[data-key='chatgpt'] { background: #10a37f; }
    .logo-wrap[data-key='gemini'] { background: #1a73e8; }
    .logo-wrap[data-key='deepseek'] { background: #2563eb; }
    .logo-wrap[data-key='claude'] { background: #c26a3c; }
    .logo-wrap[data-key='blackbox'] { background: #111827; }
    .logo-wrap[data-key='antigravity'] { background: #0284c7; }
    .logo-wrap[data-key='perplexity'] { background: #0f766e; }
    .logo-wrap[data-key='copilot'] { background: #2563eb; }
    .logo-wrap[data-key='grok'] { background: #1f2937; }
    .logo-wrap[data-key='gdrive'] { background: #1e6091; }
    .logo-wrap[data-key='mega'] { background: #d9272e; }
    .logo-wrap[data-key='mediafire'] { background: #0070f0; }
    .logo-wrap[data-key='onedrive'] { background: #0078d4; }
    .logo-wrap[data-key='dropbox'] { background: #0061ff; }
    .logo-wrap[data-key='wetransfer'] { background: #1e293b; }
    .logo-wrap[data-key='whatsapp'] { background: #16a34a; }
    .logo-wrap[data-key='telegram'] { background: #0284c7; }
    .logo-wrap[data-key='discord'] { background: #4752c4; }
    .logo-wrap[data-key='facebook'] { background: #1877f2; }
    .logo-wrap[data-key='instagram'] { background: #c13584; }
    .logo-wrap[data-key='github'] { background: #24292f; }
    .logo-wrap[data-key='stackoverflow'] { background: #d97706; }
    .logo-wrap[data-key='ollama'] { background: #1e293b; }
    .logo-wrap[data-key='lmstudio'] { background: #334155; }
    .logo-wrap[data-key='vscode'] { background: #007acc; }
    .logo-wrap[data-key='notepad'] { background: #475569; }
    .logo-wrap[data-key='terminal'] { background: #0f172a; }
    .logo-wrap[data-key='remote'] { background: #b91c1c; }
  `,
})
export class ServiceLogoComponent {
  readonly logoKey = input.required<string>();
}
