export type RuleCategory = 'ia' | 'nube' | 'mensajeria' | 'tecnico' | 'personalizado';

export interface BlockedRuleItem {
  id: string;
  name: string;
  category: RuleCategory;
  domains: string[];
  keywords: string[];
  logoKey: string;
  enabled: boolean;
  custom?: boolean;
}

export const CATEGORY_LABELS: Record<RuleCategory, string> = {
  ia: 'Inteligencia Artificial',
  nube: 'Nube y Descargas',
  mensajeria: 'Redes y Mensajería',
  tecnico: 'Repositorios y Foros',
  personalizado: 'Personalizado',
};

export const DEFAULT_BLOCKED_CATALOG: readonly BlockedRuleItem[] = [
  { id: 'chatgpt', name: 'ChatGPT / OpenAI', category: 'ia', domains: ['chatgpt.com', 'chat.openai.com', 'openai.com'], keywords: ['chatgpt', 'openai'], logoKey: 'chatgpt', enabled: true },
  { id: 'gemini', name: 'Google Gemini', category: 'ia', domains: ['gemini.google.com'], keywords: ['gemini'], logoKey: 'gemini', enabled: true },
  { id: 'deepseek', name: 'DeepSeek', category: 'ia', domains: ['deepseek.com', 'chat.deepseek.com'], keywords: ['deepseek'], logoKey: 'deepseek', enabled: true },
  { id: 'claude', name: 'Claude', category: 'ia', domains: ['claude.ai'], keywords: ['claude'], logoKey: 'claude', enabled: true },
  { id: 'blackbox', name: 'Blackbox AI', category: 'ia', domains: ['blackbox.ai'], keywords: ['blackbox'], logoKey: 'blackbox', enabled: true },
  { id: 'antigravity', name: 'Antigravity IDE', category: 'ia', domains: ['antigravity.google'], keywords: ['antigravity'], logoKey: 'antigravity', enabled: true },
  { id: 'perplexity', name: 'Perplexity', category: 'ia', domains: ['perplexity.ai'], keywords: ['perplexity'], logoKey: 'perplexity', enabled: true },
  { id: 'copilot', name: 'Microsoft Copilot', category: 'ia', domains: ['copilot.microsoft.com'], keywords: ['copilot'], logoKey: 'copilot', enabled: true },
  { id: 'grok', name: 'Grok (xAI)', category: 'ia', domains: ['grok.com'], keywords: ['grok'], logoKey: 'grok', enabled: true },

  { id: 'gdrive', name: 'Google Drive', category: 'nube', domains: ['drive.google.com', 'docs.google.com'], keywords: ['google drive', 'drive.google'], logoKey: 'gdrive', enabled: true },
  { id: 'mega', name: 'MEGA', category: 'nube', domains: ['mega.nz', 'mega.io'], keywords: ['mega.nz'], logoKey: 'mega', enabled: true },
  { id: 'mediafire', name: 'MediaFire', category: 'nube', domains: ['mediafire.com'], keywords: ['mediafire'], logoKey: 'mediafire', enabled: true },
  { id: 'onedrive', name: 'OneDrive', category: 'nube', domains: ['onedrive.live.com'], keywords: ['onedrive'], logoKey: 'onedrive', enabled: true },
  { id: 'dropbox', name: 'Dropbox', category: 'nube', domains: ['dropbox.com'], keywords: ['dropbox'], logoKey: 'dropbox', enabled: true },
  { id: 'wetransfer', name: 'WeTransfer', category: 'nube', domains: ['wetransfer.com'], keywords: ['wetransfer'], logoKey: 'wetransfer', enabled: true },

  { id: 'whatsapp', name: 'WhatsApp', category: 'mensajeria', domains: ['web.whatsapp.com', 'whatsapp.com'], keywords: ['whatsapp'], logoKey: 'whatsapp', enabled: true },
  { id: 'telegram', name: 'Telegram', category: 'mensajeria', domains: ['web.telegram.org', 't.me'], keywords: ['telegram'], logoKey: 'telegram', enabled: true },
  { id: 'discord', name: 'Discord', category: 'mensajeria', domains: ['discord.com'], keywords: ['discord'], logoKey: 'discord', enabled: true },
  { id: 'facebook', name: 'Facebook / Messenger', category: 'mensajeria', domains: ['facebook.com', 'messenger.com'], keywords: ['facebook', 'messenger'], logoKey: 'facebook', enabled: true },
  { id: 'instagram', name: 'Instagram', category: 'mensajeria', domains: ['instagram.com'], keywords: ['instagram'], logoKey: 'instagram', enabled: true },

  { id: 'github', name: 'GitHub', category: 'tecnico', domains: ['github.com'], keywords: ['github'], logoKey: 'github', enabled: true },
  { id: 'stackoverflow', name: 'Stack Overflow', category: 'tecnico', domains: ['stackoverflow.com'], keywords: ['stackoverflow'], logoKey: 'stackoverflow', enabled: true },
];

export function createCustomRule(rawInput: string, category: RuleCategory): BlockedRuleItem | null {
  const clean = rawInput.trim().replace(/^https?:\/\//i, '').split('/')[0].trim();
  if (!clean) return null;
  const lower = clean.toLowerCase();
  const isDomain = lower.includes('.') && !lower.endsWith('.exe');
  const keyword = lower.replace(/^www\./, '').replace(/\.exe$/, '').split('.')[0] || lower;
  return {
    id: `custom-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    name: clean,
    category,
    domains: isDomain ? [lower] : [],
    keywords: [lower.endsWith('.exe') ? lower : keyword],
    logoKey: isDomain ? 'custom-web' : 'custom-app',
    enabled: true,
    custom: true,
  };
}

export function extractBlockedPayload(items: readonly BlockedRuleItem[]): {
  blocked_domains: string[];
  monitored_keywords: string[];
} {
  const domains = new Set<string>();
  const keywords = new Set<string>();
  for (const item of items) {
    if (!item.enabled) continue;
    item.domains.forEach((d) => domains.add(d.toLowerCase()));
    item.keywords.forEach((k) => keywords.add(k.toLowerCase()));
  }
  return {
    blocked_domains: Array.from(domains),
    monitored_keywords: Array.from(keywords),
  };
}
