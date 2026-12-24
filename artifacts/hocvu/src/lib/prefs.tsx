import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { LlmMode } from '@/lib/api';

// Only non-sensitive presentation preferences are persisted here.
export type ThemePref = 'light' | 'dark' | 'system';
export type SttMode = 'auto' | 'server' | 'browser';
export const VOICES = [
  { id: 'vi-VN-HoaiMyNeural', label: 'Hoài My', note: 'Giọng nữ, miền Bắc' },
  { id: 'vi-VN-NamMinhNeural', label: 'Nam Minh', note: 'Giọng nam, miền Bắc' },
] as const;
export const RATES = [
  { id: '-15%', label: 'Chậm' }, { id: '+0%', label: 'Bình thường' }, { id: '+15%', label: 'Nhanh' },
] as const;

interface Prefs {
  theme: ThemePref;
  aiEnabled: boolean;
  llmMode: LlmMode;
  openAiExplain: boolean;
  voice: string;
  rate: string;
  autoSpeak: boolean;
  sttPostProcess: boolean;
  echoGuard: boolean;
  sttMode: SttMode;
}
interface PrefsCtx extends Prefs {
  resolvedTheme: 'light' | 'dark';
  set: <K extends keyof Prefs>(key: K, value: Prefs[K]) => void;
}

const KEYS: Record<keyof Prefs, string> = {
  theme: 'hv_theme', aiEnabled: 'hv_ai_enabled', llmMode: 'hv_llm_mode', openAiExplain: 'hv_open_ai_explain',
  voice: 'hv_voice', rate: 'hv_voice_rate',
  autoSpeak: 'hv_auto_speak', sttPostProcess: 'hv_stt_postprocess', echoGuard: 'hv_echo_guard',
  sttMode: 'hv_stt_mode',
};
const read = (k: string) => { try { return localStorage.getItem(k); } catch { return null; } };

function load(): Prefs {
  const theme = read(KEYS.theme);
  const voice = read(KEYS.voice);
  const rate = read(KEYS.rate);
  const rawMode = read(KEYS.llmMode);
  const legacyAi = read(KEYS.aiEnabled) === 'true';
  const llmMode: LlmMode =
    rawMode === 'api' || rawMode === 'local_qwen' || rawMode === 'off'
      ? rawMode
      : (legacyAi ? 'api' : 'off');
  const rawSttMode = read(KEYS.sttMode);
  const sttMode: SttMode = rawSttMode === 'server' || rawSttMode === 'browser' ? rawSttMode : 'auto';
  return {
    theme: theme === 'dark' || theme === 'system' ? theme : 'light',
    aiEnabled: llmMode !== 'off',
    llmMode,
    openAiExplain: llmMode !== 'off' && read(KEYS.openAiExplain) === 'true',
    voice: VOICES.some((v) => v.id === voice) ? (voice as string) : VOICES[0].id,
    rate: RATES.some((r) => r.id === rate) ? (rate as string) : '+0%',
    autoSpeak: read(KEYS.autoSpeak) === 'true',
    sttPostProcess: read(KEYS.sttPostProcess) !== 'false',
    echoGuard: read(KEYS.echoGuard) !== 'false',
    sttMode,
  };
}

const Ctx = createContext<PrefsCtx | null>(null);

export function PrefsProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState<Prefs>(load);
  const [systemDark, setSystemDark] = useState(() => window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false);

  useEffect(() => {
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)');
    if (!mq) return;
    const fn = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener('change', fn);
    return () => mq.removeEventListener('change', fn);
  }, []);

  const resolvedTheme = prefs.theme === 'system' ? (systemDark ? 'dark' : 'light') : prefs.theme;
  useEffect(() => {
    document.documentElement.classList.toggle('dark', resolvedTheme === 'dark');
    document.documentElement.style.colorScheme = resolvedTheme;
  }, [resolvedTheme]);

  // Keep tabs in sync when another tab changes a preference.
  useEffect(() => {
    const fn = (e: StorageEvent) => { if (e.key && Object.values(KEYS).includes(e.key)) setPrefs(load()); };
    window.addEventListener('storage', fn);
    return () => window.removeEventListener('storage', fn);
  }, []);

  const set = useCallback(<K extends keyof Prefs>(key: K, value: Prefs[K]) => {
    setPrefs((p) => {
      if (key === 'llmMode') {
        const nextMode = value as LlmMode;
        const nextEnabled = nextMode !== 'off';
        const nextOpenAi = nextEnabled ? p.openAiExplain : false;
        try {
          localStorage.setItem(KEYS.llmMode, nextMode);
          localStorage.setItem(KEYS.aiEnabled, String(nextEnabled));
          if (!nextEnabled) localStorage.setItem(KEYS.openAiExplain, 'false');
        } catch { /* ignore */ }
        return { ...p, llmMode: nextMode, aiEnabled: nextEnabled, openAiExplain: nextOpenAi };
      }
      if (key === 'aiEnabled') {
        const nextEnabled = Boolean(value);
        const nextMode: LlmMode = nextEnabled ? (p.llmMode === 'off' ? 'api' : p.llmMode) : 'off';
        const nextOpenAi = nextEnabled ? p.openAiExplain : false;
        try {
          localStorage.setItem(KEYS.aiEnabled, String(nextEnabled));
          localStorage.setItem(KEYS.llmMode, nextMode);
          if (!nextEnabled) localStorage.setItem(KEYS.openAiExplain, 'false');
        } catch { /* ignore */ }
        return { ...p, aiEnabled: nextEnabled, llmMode: nextMode, openAiExplain: nextOpenAi };
      }
      try { localStorage.setItem(KEYS[key], String(value)); } catch { /* ignore */ }
      return { ...p, [key]: value };
    });
  }, []);

  const value = useMemo(() => ({ ...prefs, resolvedTheme, set }), [prefs, resolvedTheme, set]) as PrefsCtx;
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrefs(): PrefsCtx {
  const v = useContext(Ctx);
  if (!v) throw new Error('usePrefs outside PrefsProvider');
  return v;
}
