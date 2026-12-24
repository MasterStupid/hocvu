import { useCallback, useEffect, useRef, useState } from 'react';
import { api, apiUrl, describeError } from '@/lib/api';
import { isLikelySpeakerEcho, normalizeSpeechTranscript, speechText } from '@/lib/format';
import type { SttMode } from '@/lib/prefs';

/* ---------- Mobile & Browser Capability Detection ---------- */
export function isMobileBrowser(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  if (/Android|iPhone|iPad|iPod|Mobile|IEMobile|Opera Mini/i.test(ua)) return true;
  if (typeof window !== 'undefined' && window.matchMedia?.('(pointer: coarse)').matches) return true;
  return false;
}

export function isIosBrowser(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  return /iPhone|iPad|iPod/i.test(ua) || (ua.includes('Macintosh') && typeof document !== 'undefined' && 'ontouchend' in document);
}

export function isInAppBrowser(): boolean {
  if (typeof navigator === 'undefined') return false;
  return /Zalo|FBAN|FBAV|Instagram|Line\/|MicroMessenger|Messenger/i.test(navigator.userAgent || '');
}

export function canRecordAudio(): boolean {
  return (
    typeof window !== 'undefined'
    && typeof navigator !== 'undefined'
    && !!navigator.mediaDevices?.getUserMedia
    && typeof MediaRecorder !== 'undefined'
  );
}

export function pickRecorderMime(): { mimeType: string; ext: string } {
  const candidates: Array<{ mimeType: string; ext: string }> = [
    { mimeType: 'audio/webm;codecs=opus', ext: 'webm' },
    { mimeType: 'audio/webm', ext: 'webm' },
    { mimeType: 'audio/mp4', ext: 'm4a' },
    { mimeType: 'audio/aac', ext: 'aac' },
    { mimeType: 'audio/ogg;codecs=opus', ext: 'ogg' },
  ];
  if (typeof MediaRecorder !== 'undefined' && typeof MediaRecorder.isTypeSupported === 'function') {
    for (const c of candidates) {
      try {
        if (MediaRecorder.isTypeSupported(c.mimeType)) return c;
      } catch { /* try next */ }
    }
  }
  return isIosBrowser() ? { mimeType: 'audio/mp4', ext: 'm4a' } : { mimeType: 'audio/webm', ext: 'webm' };
}

/** Collapse duplicated incremental phrases commonly emitted by Android Chrome Web Speech API. */
export function dedupeSpeechParts(parts: string[]): string {
  const out: string[] = [];
  for (const raw of parts) {
    const p = raw.trim();
    if (!p) continue;
    const prev = out[out.length - 1];
    if (!prev) { out.push(p); continue; }
    const pLow = p.toLocaleLowerCase('vi-VN');
    const prevLow = prev.toLocaleLowerCase('vi-VN');
    if (pLow === prevLow) continue;
    if (pLow.startsWith(prevLow)) {
      out[out.length - 1] = p;
      continue;
    }
    if (prevLow.endsWith(pLow)) continue;
    out.push(p);
  }
  return out.join(' ');
}

/** Create a tiny 44-byte silent WAV Blob (CSP-safe with `media-src 'self' blob:`) to unlock mobile autoplay. */
function createSilentWavBlob(): Blob {
  const buf = new ArrayBuffer(44 + 2);
  const v = new DataView(buf);
  const w = (off: number, s: string) => { for (let i = 0; i < s.length; i += 1) v.setUint8(off + i, s.charCodeAt(i)); };
  w(0, 'RIFF');
  v.setUint32(4, 38, true);
  w(8, 'WAVE');
  w(12, 'fmt ');
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); // PCM
  v.setUint16(22, 1, true); // mono
  v.setUint32(24, 8000, true);
  v.setUint32(28, 16000, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  w(36, 'data');
  v.setUint32(40, 2, true);
  v.setInt16(44, 0, true);
  return new Blob([buf], { type: 'audio/wav' });
}

/* ---------- Screen Wake Lock (keeps phone screen awake during Live Voice) ---------- */
export function useWakeLock(active: boolean) {
  useEffect(() => {
    if (!active || typeof navigator === 'undefined') return;
    const wl = (navigator as unknown as { wakeLock?: { request: (t: 'screen') => Promise<{ release: () => Promise<void> }> } }).wakeLock;
    if (!wl?.request) return;
    let released = false;
    let sentinel: { release: () => Promise<void> } | null = null;

    const acquire = async () => {
      if (released || document.visibilityState !== 'visible') return;
      try {
        sentinel = await wl.request('screen');
      } catch { /* battery saver or unsupported */ }
    };
    const onVisibility = () => {
      if (document.visibilityState === 'visible') void acquire();
    };
    void acquire();
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      released = true;
      document.removeEventListener('visibilitychange', onVisibility);
      void sentinel?.release().catch(() => {});
      sentinel = null;
    };
  }, [active]);
}

/* ---------- Text to speech: server MP3 first, browser voice as fallback ---------- */
export type SpeechSource = 'server' | 'browser';
export interface SpeakOptions {
  /** Called once when this utterance ends naturally (or fails), never when manually stopped/superseded. */
  onDone?: (completed: boolean) => void;
  /** Optional low-latency deadline (ms) for server TTS before switching to browser voice. */
  fastTimeoutMs?: number;
}

const browserSynth = (): SpeechSynthesis | null =>
  typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined'
    ? window.speechSynthesis : null;

/** A voice, `undefined` when the list is still unknown, or `null` when no Vietnamese voice exists. */
async function vietnameseVoice(synth: SpeechSynthesis): Promise<SpeechSynthesisVoice | null | undefined> {
  let voices = synth.getVoices();
  if (!voices.length) {
    // Chrome fills the list asynchronously; do not wait indefinitely.
    voices = await new Promise<SpeechSynthesisVoice[]>((resolve) => {
      const done = () => { clearTimeout(timer); synth.removeEventListener?.('voiceschanged', done); resolve(synth.getVoices()); };
      const timer = setTimeout(done, 800);
      synth.addEventListener?.('voiceschanged', done);
    });
  }
  if (!voices.length) return undefined;
  return voices.find((v) => /^vi([-_]|$)/i.test(v.lang)) ?? null;
}

/** Long utterances are cut off by some browsers, so speak sentence-sized parts. */
export function speechChunks(text: string, max = 180): string[] {
  const parts: string[] = [];
  for (const sentence of text.split(/(?<=[.!?;:])\s+|\n+/).map((x) => x.trim()).filter(Boolean)) {
    let rest = sentence;
    while (rest.length > max) {
      const cut = rest.lastIndexOf(' ', max);
      const at = cut > max / 2 ? cut : max;
      parts.push(rest.slice(0, at).trim());
      rest = rest.slice(at).trim();
    }
    if (rest) parts.push(rest);
  }
  return parts;
}

const browserRate = (rate: string) => {
  const pct = Number.parseInt(rate, 10);
  return Number.isFinite(pct) ? Math.min(2, Math.max(0.5, 1 + pct / 100)) : 1;
};

export interface SpeakerHandle {
  activeKey: string | null;
  phase: 'idle' | 'loading' | 'playing';
  source: SpeechSource;
  progress: number;
  duration: number;
  error: string | null;
  lastSpokenRef: { current: string };
  clearError: () => void;
  unlock?: () => void;
  speak: (key: string, text: string, opts?: SpeakOptions) => Promise<void>;
  stop: () => void;
}

export function useSpeaker(voice: string, rate: string): SpeakerHandle {
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [phase, setPhase] = useState<'idle' | 'loading' | 'playing'>('idle');
  const [source, setSource] = useState<SpeechSource>('server');
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const persistentAudioRef = useRef<HTMLAudioElement | null>(null);
  const unlockedRef = useRef(false);
  const ctrlRef = useRef<AbortController | null>(null);
  const idRef = useRef(0);
  const mountedRef = useRef(true);
  const lastSpokenRef = useRef('');
  const serverCooldownUntilRef = useRef(0);

  const release = () => {
    const a = audioRef.current;
    audioRef.current = null;
    if (a) {
      a.onended = null;
      a.onerror = null;
      a.ontimeupdate = null;
      a.onloadedmetadata = null;
      a.pause();
      a.removeAttribute('src');
      a.load();
    }
  };

  /** Unlock a single persistent HTMLAudioElement synchronously inside a user tap (fixes mobile iOS/Android autoplay blocks). */
  const unlock = useCallback(() => {
    if (typeof Audio === 'undefined') return;
    try {
      if (!persistentAudioRef.current) {
        const el = new Audio();
        el.preload = 'auto';
        (el as unknown as { playsInline?: boolean }).playsInline = true;
        persistentAudioRef.current = el;
      }
      if (!unlockedRef.current && typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function') {
        const el = persistentAudioRef.current;
        const blobUrl = URL.createObjectURL(createSilentWavBlob());
        el.src = blobUrl;
        el.muted = true;
        const p = el.play();
        unlockedRef.current = true;
        const cleanup = () => {
          try { el.pause(); el.muted = false; } catch { /* ignore */ }
          try { URL.revokeObjectURL(blobUrl); } catch { /* ignore */ }
        };
        if (p && typeof p.then === 'function') {
          void p.then(cleanup).catch(() => { unlockedRef.current = false; cleanup(); });
        } else {
          cleanup();
        }
      }
    } catch { /* ignore in test/headless environments */ }
    try {
      const synth = browserSynth();
      synth?.getVoices();
      synth?.resume?.();
    } catch { /* ignore */ }
  }, []);

  // Every playback path shares this lifecycle: invalidate ownership first so
  // late audio/speech callbacks cannot restart or finish a newer request.
  const stop = useCallback(() => {
    idRef.current += 1;
    ctrlRef.current?.abort();
    ctrlRef.current = null;
    release();
    try { browserSynth()?.cancel(); } catch { /* nothing is speaking */ }
    setActiveKey(null);
    setPhase('idle');
    setProgress(0);
    setDuration(0);
  }, []);

  /** Resolves false when this browser cannot read Vietnamese aloud. */
  const speakWithBrowser = useCallback(async (id: number, text: string, onDone?: (completed: boolean) => void): Promise<boolean> => {
    const synth = browserSynth();
    if (!synth) return false;
    const chosen = await vietnameseVoice(synth);
    if (id !== idRef.current) return true;
    if (chosen === null) return false;
    const parts = speechChunks(text);
    if (!parts.length) return false;
    let index = 0;
    const finish = (completed: boolean, message?: string) => {
      if (id !== idRef.current) return;
      idRef.current += 1;
      try { synth.cancel(); } catch { /* already silent */ }
      setActiveKey(null); setPhase('idle'); setProgress(0); setDuration(0);
      if (message) setError(message);
      onDone?.(completed);
    };
    const next = () => {
      if (id !== idRef.current) return;
      if (index >= parts.length) { finish(true); return; }
      const utterance = new SpeechSynthesisUtterance(parts[index]);
      const currentIdx = index;
      index += 1;
      utterance.lang = 'vi-VN';
      if (chosen) utterance.voice = chosen;
      utterance.rate = browserRate(rate);
      utterance.onend = () => {
        if (id === idRef.current) setProgress(Math.min(1, (currentIdx + 1) / parts.length));
        next();
      };
      utterance.onerror = (event) => {
        if (id !== idRef.current || event.error === 'canceled' || event.error === 'interrupted') return;
        finish(false, 'Trình duyệt không đọc được câu trả lời. Hãy thử lại sau ít phút.');
      };
      synth.speak(utterance);
    };
    try { synth.cancel(); } catch { /* already silent */ }
    setSource('browser'); setPhase('playing'); setProgress(0); setDuration(0);
    next();
    return true;
  }, [rate]);

  const speak = useCallback(async (key: string, text: string, opts?: SpeakOptions) => {
    if (!mountedRef.current) return;
    stop();
    const id = idRef.current;
    const ctrl = new AbortController();
    ctrlRef.current = ctrl;
    const spoken = speechText(text).slice(0, 4000);
    lastSpokenRef.current = spoken;
    setActiveKey(key); setPhase('loading'); setSource('server'); setProgress(0); setDuration(0); setError(null);
    const fastMs = opts?.fastTimeoutMs && opts.fastTimeoutMs > 0 ? opts.fastTimeoutMs : 0;
    // The audio error event and a rejected play() promise can both report the
    // same failure; only the first may start the browser voice.
    let fellBack = false;
    const fallback = async (message: string) => {
      if (fellBack || id !== idRef.current) return;
      fellBack = true;
      release();
      const ok = await speakWithBrowser(id, spoken, opts?.onDone);
      if (ok || id !== idRef.current) return;
      setActiveKey(null); setPhase('idle'); setProgress(0); setDuration(0);
      setError(`${message} Trình duyệt này cũng không có giọng đọc tiếng Việt để thay thế.`);
      opts?.onDone?.(false);
    };
    if (fastMs > 0 && Date.now() < serverCooldownUntilRef.current) {
      const ok = await speakWithBrowser(id, spoken, opts?.onDone);
      if (ok || id !== idRef.current) return;
    }
    let timedOut = false;
    let deadlineTimer: ReturnType<typeof setTimeout> | null = null;
    if (fastMs > 0) {
      deadlineTimer = setTimeout(() => {
        timedOut = true;
        ctrl.abort();
      }, fastMs);
    }
    try {
      const { audio_url } = await api.tts(spoken, voice, rate, ctrl.signal);
      if (deadlineTimer !== null) { clearTimeout(deadlineTimer); deadlineTimer = null; }
      serverCooldownUntilRef.current = 0;
      if (id !== idRef.current) return;
      const resolvedSrc = apiUrl(audio_url);
      let audio: HTMLAudioElement;
      if (persistentAudioRef.current && unlockedRef.current) {
        audio = persistentAudioRef.current;
        audio.muted = false;
        audio.src = resolvedSrc;
      } else {
        audio = new Audio(resolvedSrc);
      }
      audioRef.current = audio;
      audio.onloadedmetadata = () => {
        if (id === idRef.current && Number.isFinite(audio.duration) && audio.duration > 0) setDuration(audio.duration);
      };
      audio.ontimeupdate = () => {
        if (id === idRef.current && Number.isFinite(audio.duration) && audio.duration > 0) {
          setProgress(Math.min(1, audio.currentTime / audio.duration));
        }
      };
      audio.onended = () => {
        if (id === idRef.current) {
          release();
          setActiveKey(null); setPhase('idle'); setProgress(0); setDuration(0);
          opts?.onDone?.(true);
        }
      };
      audio.onerror = () => { void fallback('Không phát được tệp âm thanh.'); };
      await audio.play();
      if (id === idRef.current && !fellBack) setPhase('playing');
    } catch (e) {
      if (deadlineTimer !== null) { clearTimeout(deadlineTimer); deadlineTimer = null; }
      if (id !== idRef.current) return;
      if (timedOut) {
        serverCooldownUntilRef.current = Date.now() + 60_000;
        await fallback('Giọng đọc máy chủ phản hồi chậm.');
        return;
      }
      if (e instanceof DOMException && e.name === 'AbortError') { release(); setActiveKey(null); setPhase('idle'); return; }
      if (e instanceof DOMException && e.name === 'NotAllowedError') {
        release(); setActiveKey(null); setPhase('idle');
        setError('Trình duyệt chặn tự phát âm thanh. Hãy bấm Nghe để phát.');
        opts?.onDone?.(false);
        return;
      }
      if (fastMs > 0) serverCooldownUntilRef.current = Date.now() + 60_000;
      await fallback(describeError(e, 'Không tạo được giọng đọc.'));
    }
  }, [rate, speakWithBrowser, stop, voice]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false; idRef.current += 1; ctrlRef.current?.abort(); release();
      persistentAudioRef.current = null;
      unlockedRef.current = false;
      try { browserSynth()?.cancel(); } catch { /* nothing is speaking */ }
    };
  }, []);

  const clearError = useCallback(() => setError(null), []);

  return {
    activeKey, phase, source, progress, duration, error,
    lastSpokenRef,
    clearError,
    unlock,
    speak, stop,
  };
}

/* ---------- Optional real-time microphone volume meter (Web Audio API) ---------- */
export function useMicLevel(enabled: boolean): number {
  const [level, setLevel] = useState(0);

  useEffect(() => {
    // Skip parallel getUserMedia on mobile devices so the OS never steals mic focus from Web Speech API.
    if (!enabled || isMobileBrowser() || typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setLevel(0);
      return;
    }
    const AudioCtx = (window as unknown as { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext }).AudioContext
      || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) { setLevel(0); return; }

    let cancelled = false;
    let raf = 0;
    let stream: MediaStream | null = null;
    let ctx: AudioContext | null = null;
    let lastEmitAt = 0;
    let lastValue = 0;

    navigator.mediaDevices.getUserMedia({ audio: true })
      .then((s) => {
        if (cancelled) { s.getTracks().forEach((t) => t.stop()); return; }
        stream = s;
        ctx = new AudioCtx();
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        const source = ctx.createMediaStreamSource(s);
        source.connect(analyser);
        const data = new Uint8Array(analyser.frequencyBinCount);
        const tick = (now: number) => {
          if (cancelled) return;
          if (now - lastEmitAt >= 80) {
            analyser.getByteTimeDomainData(data);
            let sum = 0;
            for (let i = 0; i < data.length; i += 1) {
              const v = (data[i] - 128) / 128;
              sum += v * v;
            }
            const rms = Math.sqrt(sum / data.length);
            const next = Math.min(1, rms * 3.8);
            if (Math.abs(next - lastValue) >= 0.025 || (next < 0.01 && lastValue !== 0)) {
              lastValue = next < 0.01 ? 0 : next;
              lastEmitAt = now;
              setLevel(lastValue);
            }
          }
          raf = requestAnimationFrame(tick);
        };
        raf = requestAnimationFrame(tick);
      })
      .catch(() => { if (!cancelled) setLevel(0); });

    return () => {
      cancelled = true;
      if (raf) cancelAnimationFrame(raf);
      stream?.getTracks().forEach((t) => t.stop());
      void ctx?.close();
      setLevel(0);
    };
  }, [enabled]);

  return level;
}

/* ---------- Speech recognition (vi-VN) ---------- */
interface RecognitionResultLike { isFinal: boolean; 0: { transcript: string } }
interface RecognitionEventLike { resultIndex: number; results: ArrayLike<RecognitionResultLike> }
interface RecognitionLike {
  lang: string; interimResults: boolean; continuous: boolean;
  start(): void; stop(): void; abort(): void;
  onstart: (() => void) | null; onend: (() => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onresult: ((e: RecognitionEventLike) => void) | null;
}
type RecognitionCtor = new () => RecognitionLike;

const getCtor = (): RecognitionCtor | null => {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
};

export type ResolvedSttEngine = 'server' | 'browser' | 'none';

export function resolveSttEngine(mode: SttMode, serverSttAvailable: boolean): ResolvedSttEngine {
  const hasBrowser = !!getCtor();
  const hasRecorder = canRecordAudio();
  const serverReady = serverSttAvailable && hasRecorder;

  if (mode === 'server') return serverReady ? 'server' : (hasBrowser ? 'browser' : 'none');
  if (mode === 'browser') return hasBrowser ? 'browser' : (serverReady ? 'server' : 'none');
  // Auto mode: prefer Server STT on mobile / iOS / in-app browsers / Firefox/Safari without Web Speech API
  if (serverReady && (!hasBrowser || isMobileBrowser() || isInAppBrowser())) return 'server';
  if (hasBrowser) return 'browser';
  if (serverReady) return 'server';
  return 'none';
}

export interface DictationOptions {
  serverSttAvailable?: boolean;
  sttMode?: SttMode;
}

export function useDictation(onText: (text: string, final: boolean) => void, opts?: DictationOptions) {
  const engine = resolveSttEngine(opts?.sttMode ?? 'auto', Boolean(opts?.serverSttAvailable));
  const supported = engine !== 'none';
  const [phase, setPhase] = useState<'idle' | 'starting' | 'listening' | 'stopping'>('idle');
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<RecognitionLike | null>(null);
  const mediaRecRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const sttAbortRef = useRef<AbortController | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const stoppingRef = useRef(false);
  const mountedRef = useRef(true);
  const cbRef = useRef(onText);
  cbRef.current = onText;
  const engineRef = useRef<ResolvedSttEngine>(engine);
  engineRef.current = engine;

  // Detach first: browsers may deliver queued events even after abort().
  const detach = useCallback(() => {
    const rec = recRef.current;
    recRef.current = null;
    stoppingRef.current = false;
    if (timeoutRef.current !== null) clearTimeout(timeoutRef.current);
    timeoutRef.current = null;
    if (rec) rec.onstart = rec.onend = rec.onerror = rec.onresult = null;
    return rec;
  }, []);

  const cleanupMedia = useCallback(() => {
    sttAbortRef.current?.abort();
    sttAbortRef.current = null;
    const mr = mediaRecRef.current;
    mediaRecRef.current = null;
    if (mr) {
      mr.ondataavailable = null;
      mr.onstop = null;
      mr.onerror = null;
      if (mr.state !== 'inactive') {
        try { mr.stop(); } catch { /* ignore */ }
      }
    }
    mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
    mediaStreamRef.current = null;
    if (timeoutRef.current !== null) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
  }, []);

  const abort = useCallback(() => {
    const rec = detach();
    try { rec?.abort(); } catch { /* already ended */ }
    cleanupMedia();
    if (mountedRef.current) setPhase('idle');
  }, [cleanupMedia, detach]);

  const stop = useCallback(() => {
    if (mediaRecRef.current) {
      const mr = mediaRecRef.current;
      if (mr.state === 'recording') {
        setPhase('stopping');
        try { mr.stop(); } catch { abort(); }
      } else {
        abort();
      }
      return;
    }
    const rec = recRef.current;
    if (!rec) return;
    stoppingRef.current = true;
    setPhase('stopping');
    if (timeoutRef.current !== null) clearTimeout(timeoutRef.current);
    // Allow the recognizer to return its final transcript, but never get stuck.
    timeoutRef.current = setTimeout(() => {
      if (recRef.current === rec) abort();
    }, 5000);
    try { rec.stop(); } catch { abort(); }
  }, [abort]);

  const startServerRecorder = useCallback(() => {
    if (window.isSecureContext === false) {
      setError('Micro cần kết nối HTTPS. Hãy mở ứng dụng bằng liên kết bảo mật.');
      return;
    }
    setError(null);
    setPhase('starting');
    navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    }).then((stream) => {
      if (!mountedRef.current) { stream.getTracks().forEach((t) => t.stop()); return; }
      mediaStreamRef.current = stream;
      const { mimeType, ext } = pickRecorderMime();
      let mr: MediaRecorder;
      try {
        mr = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      } catch {
        mr = new MediaRecorder(stream);
      }
      const chunks: Blob[] = [];
      mr.ondataavailable = (ev) => { if (ev.data && ev.data.size > 0) chunks.push(ev.data); };
      mr.onerror = () => {
        cleanupMedia();
        if (mountedRef.current) {
          setPhase('idle');
          setError('Không thể ghi âm từ micro. Kiểm tra quyền micro rồi thử lại.');
        }
      };
      mr.onstop = () => {
        const typeUsed = mr.mimeType || mimeType || 'audio/webm';
        mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
        mediaStreamRef.current = null;
        mediaRecRef.current = null;
        if (timeoutRef.current !== null) { clearTimeout(timeoutRef.current); timeoutRef.current = null; }
        const blob = new Blob(chunks, { type: typeUsed });
        if (!mountedRef.current || blob.size < 256) {
          if (mountedRef.current) setPhase('idle');
          return;
        }
        const ctrl = new AbortController();
        sttAbortRef.current = ctrl;
        setPhase('stopping');
        void api.stt(blob, `dictation.${ext}`, ctrl.signal)
          .then((res) => {
            if (!mountedRef.current) return;
            sttAbortRef.current = null;
            setPhase('idle');
            if (res.text) cbRef.current(res.text, true);
            else setError('Không nghe rõ lời nói. Hãy bấm micro và nói rõ hơn.');
          })
          .catch((e) => {
            if (!mountedRef.current) return;
            sttAbortRef.current = null;
            setPhase('idle');
            if (e instanceof DOMException && e.name === 'AbortError') return;
            setError(describeError(e, 'Không nhận dạng được giọng nói.'));
          });
      };
      mediaRecRef.current = mr;
      mr.start(250);
      setPhase('listening');
      timeoutRef.current = setTimeout(() => {
        if (mediaRecRef.current === mr && mr.state === 'recording') {
          try { mr.stop(); } catch { abort(); }
        }
      }, 30_000);
    }).catch((err: unknown) => {
      cleanupMedia();
      if (!mountedRef.current) return;
      setPhase('idle');
      const name = err instanceof DOMException ? err.name : '';
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        setError('Chưa được cấp quyền micro. Hãy cho phép micro trong trình duyệt rồi thử lại.');
      } else {
        setError('Không mở được micro. Hãy kiểm tra thiết bị hoặc ứng dụng đang dùng micro.');
      }
    });
  }, [abort, cleanupMedia]);

  const start = useCallback(() => {
    if (!mountedRef.current) return;
    if (recRef.current || mediaRecRef.current) { stop(); return; }
    if (engineRef.current === 'server') {
      startServerRecorder();
      return;
    }
    const Ctor = getCtor();
    if (!Ctor) { setError('Trình duyệt này chưa hỗ trợ nhận dạng giọng nói. Hãy dùng Chrome/Safari hoặc nhập bằng bàn phím.'); return; }
    if (window.isSecureContext === false) { setError('Micro cần kết nối HTTPS. Hãy mở ứng dụng bằng liên kết bảo mật.'); return; }
    let rec: RecognitionLike;
    try { rec = new Ctor(); } catch { setError('Không khởi động được dịch vụ nhận dạng giọng nói.'); return; }
    const current = () => mountedRef.current && recRef.current === rec;
    const fail = (message: string) => {
      if (!current()) return;
      abort();
      setError(message);
    };
    const armTimeout = (ms: number, message: string) => {
      if (timeoutRef.current !== null) clearTimeout(timeoutRef.current);
      timeoutRef.current = setTimeout(() => fail(message), ms);
    };
    rec.lang = 'vi-VN'; rec.interimResults = true; rec.continuous = false;
    rec.onstart = () => {
      if (!current() || stoppingRef.current) return;
      setPhase('listening');
      armTimeout(60000, 'Đã dừng micro sau một phút. Bạn có thể sửa bản chép lời hoặc bấm micro để nói tiếp.');
    };
    rec.onend = () => {
      if (!current()) return;
      detach();
      setPhase('idle');
    };
    rec.onerror = (e) => {
      if (!current()) return;
      if (e.error === 'aborted') { abort(); return; }
      const messages: Record<string, string> = {
        'not-allowed': 'Chưa được cấp quyền micro. Hãy cho phép micro trong trình duyệt rồi thử lại.',
        'service-not-allowed': 'Trình duyệt không cho phép dịch vụ nhận dạng giọng nói. Hãy kiểm tra quyền hoặc nhập bằng bàn phím.',
        'no-speech': 'Không nghe thấy lời nói. Bấm micro để thử lại.',
        'audio-capture': 'Không tìm thấy micro khả dụng. Hãy kiểm tra thiết bị và ứng dụng đang dùng micro.',
        network: 'Dịch vụ nhận dạng giọng nói mất kết nối. Bản chép lời hiện tại vẫn được giữ; bạn có thể sửa rồi gửi.',
      };
      fail(messages[e.error] || 'Không nhận dạng được giọng nói. Hãy thử lại hoặc nhập bằng bàn phím.');
    };
    rec.onresult = (e) => {
      if (!current()) return;
      // results is cumulative. resultIndex only identifies the first changed
      // result; reading from there loses earlier final phrases.
      const text: string[] = [];
      let final = e.results.length > 0;
      for (let i = 0; i < e.results.length; i += 1) {
        text.push(e.results[i][0].transcript.trim());
        final = final && e.results[i].isFinal;
      }
      cbRef.current(dedupeSpeechParts(text).slice(0, 4000), final);
    };
    recRef.current = rec;
    setError(null);
    setPhase('starting');
    armTimeout(20000, 'Chưa khởi động được micro. Hãy kiểm tra quyền truy cập rồi thử lại.');
    try { rec.start(); } catch { fail('Không khởi động được micro.'); }
  }, [abort, detach, startServerRecorder, stop]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      const rec = detach();
      try { rec?.abort(); } catch { /* already ended */ }
      cleanupMedia();
    };
  }, [cleanupMedia, detach]);

  return { supported, engine, phase, listening: phase !== 'idle', error, clearError: () => setError(null), start, stop, abort };
}

/* ---------- Hands-Free + Mobile Hybrid Live Conversational Voice Assistant ---------- */
export type LiveVoicePhase = 'off' | 'listening' | 'processing' | 'speaking' | 'cooldown' | 'paused';

export interface LiveVoiceOptions {
  canSend: boolean;
  sttPostProcess: boolean;
  echoGuard: boolean;
  speaker: SpeakerHandle;
  serverSttAvailable?: boolean;
  sttMode?: SttMode;
  onTurn: (question: string) => Promise<{ ok: true; speech: string } | { ok: false }>;
}

const ECHO_GUARD_WINDOW_MS = 9000;
const ACOUSTIC_COOLDOWN_MS = 450;
const UTTERANCE_SILENCE_MS = 850;
const SHORT_UTTERANCE_SILENCE_MS = 1200;
const LIVE_TTS_FAST_TIMEOUT_MS = 2200;
const SERVER_VAD_SPEECH_RMS = 0.026;
const SERVER_VAD_SILENCE_RMS = 0.018;
const SERVER_VAD_SILENCE_MS = 1350;
const SERVER_MAX_RECORD_MS = 25_000;
const SERVER_NO_SPEECH_TIMEOUT_MS = 10_000;

export function useLiveVoice({
  canSend,
  sttPostProcess,
  echoGuard,
  speaker,
  serverSttAvailable = false,
  sttMode = 'auto',
  onTurn,
}: LiveVoiceOptions) {
  const activeEngine = resolveSttEngine(sttMode, serverSttAvailable);
  const supported = activeEngine !== 'none';
  const mobile = isMobileBrowser();
  const [phase, setPhase] = useState<LiveVoicePhase>('off');
  const [interimText, setInterimText] = useState('');
  const [statusNote, setStatusNote] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [turnsCount, setTurnsCount] = useState(0);
  const [serverMicLevel, setServerMicLevel] = useState(0);
  const [recordingSpeech, setRecordingSpeech] = useState(false);

  const sessionRef = useRef(0);
  const recRef = useRef<RecognitionLike | null>(null);
  const mediaRecRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const vadRafRef = useRef<number>(0);
  const sttAbortRef = useRef<AbortController | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const commitNowRef = useRef<(() => void) | null>(null);
  const echoGuardUntilRef = useRef(0);
  const mountedRef = useRef(true);
  const phaseRef = useRef<LiveVoicePhase>('off');
  phaseRef.current = phase;

  const optsRef = useRef({ canSend, sttPostProcess, echoGuard, speaker, onTurn, activeEngine });
  optsRef.current = { canSend, sttPostProcess, echoGuard, speaker, onTurn, activeEngine };

  // Keep phone screen awake while Live Voice is active
  useWakeLock(phase !== 'off' && phase !== 'paused');

  const clearSilenceTimer = useCallback(() => {
    if (silenceTimerRef.current !== null) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
  }, []);

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const detachMedia = useCallback(() => {
    if (vadRafRef.current) { cancelAnimationFrame(vadRafRef.current); vadRafRef.current = 0; }
    sttAbortRef.current?.abort();
    sttAbortRef.current = null;
    const mr = mediaRecRef.current;
    mediaRecRef.current = null;
    if (mr) {
      mr.ondataavailable = null;
      mr.onstop = null;
      mr.onerror = null;
      if (mr.state !== 'inactive') {
        try { mr.stop(); } catch { /* ignore */ }
      }
    }
    mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
    mediaStreamRef.current = null;
    const ctx = audioCtxRef.current;
    audioCtxRef.current = null;
    if (ctx) { void ctx.close().catch(() => {}); }
    if (mountedRef.current) {
      setServerMicLevel(0);
      setRecordingSpeech(false);
    }
  }, []);

  const detachRec = useCallback(() => {
    clearSilenceTimer();
    commitNowRef.current = null;
    const rec = recRef.current;
    recRef.current = null;
    if (rec) rec.onstart = rec.onend = rec.onerror = rec.onresult = null;
    return rec;
  }, [clearSilenceTimer]);

  const stopLive = useCallback(() => {
    sessionRef.current += 1;
    clearTimer();
    const rec = detachRec();
    try { rec?.abort(); } catch { /* already ended */ }
    detachMedia();
    optsRef.current.speaker.stop();
    if (mountedRef.current) {
      setPhase('off');
      setInterimText('');
      setStatusNote('');
    }
  }, [clearTimer, detachMedia, detachRec]);

  const openMicRef = useRef<(session: number) => void>(() => {});

  const scheduleListen = useCallback((session: number, delayMs: number, note = '') => {
    clearTimer();
    if (!mountedRef.current || session !== sessionRef.current) return;
    setPhase('cooldown');
    if (note) setStatusNote(note);
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      if (mountedRef.current && session === sessionRef.current) {
        openMicRef.current(session);
      }
    }, delayMs);
  }, [clearTimer]);

  const handleFinalUtterance = useCallback(async (session: number, rawTranscript: string) => {
    if (!mountedRef.current || session !== sessionRef.current) return;
    const { sttPostProcess: clean, echoGuard: guard, speaker: spk, onTurn: runTurn } = optsRef.current;
    const transcript = (clean ? normalizeSpeechTranscript(rawTranscript) : rawTranscript.trim()).slice(0, 4000);
    if (!transcript) {
      scheduleListen(session, 400);
      return;
    }
    if (guard && Date.now() < echoGuardUntilRef.current && isLikelySpeakerEcho(transcript, spk.lastSpokenRef.current)) {
      setInterimText('');
      scheduleListen(session, 500, 'Đã bỏ qua âm vọng từ loa — mời bạn nói câu hỏi.');
      return;
    }
    setPhase('processing');
    setInterimText(transcript);
    setStatusNote('Đang truy xuất điều khoản quy chế…');
    try {
      const res = await runTurn(transcript);
      if (!mountedRef.current || session !== sessionRef.current) return;
      if (!res.ok) {
        setPhase('paused');
        setInterimText('');
        setStatusNote('Chưa nhận được câu trả lời. Bấm Tiếp tục để hỏi lại.');
        return;
      }
      setTurnsCount((n) => n + 1);
      setInterimText('');
      setPhase('speaking');
      setStatusNote('Đang đọc câu trả lời (bấm Ngắt lời để hỏi tiếp ngay)');
      void spk.speak(`live-${session}-${Date.now()}`, res.speech, {
        fastTimeoutMs: LIVE_TTS_FAST_TIMEOUT_MS,
        onDone: () => {
          if (!mountedRef.current || session !== sessionRef.current) return;
          echoGuardUntilRef.current = Date.now() + ECHO_GUARD_WINDOW_MS;
          // On iOS Safari using browser Web Speech API, auto-reopening mic without a tap often fails;
          // Server STT (MediaRecorder) works cleanly on iOS after cooldown!
          if (isIosBrowser() && optsRef.current.activeEngine === 'browser') {
            setPhase('paused');
            setStatusNote('Đã đọc xong. Chạm nút micro để nói câu hỏi tiếp theo.');
            return;
          }
          scheduleListen(session, ACOUSTIC_COOLDOWN_MS, 'Chuẩn bị mở lại micro cho lượt tiếp theo…');
        },
      });
    } catch {
      if (!mountedRef.current || session !== sessionRef.current) return;
      setPhase('paused');
      setStatusNote('Gặp sự cố khi gửi câu hỏi. Bấm Tiếp tục để nói lại.');
    }
  }, [scheduleListen]);

  const openServerMic = useCallback((session: number) => {
    if (!mountedRef.current || session !== sessionRef.current) return;
    if (window.isSecureContext === false) {
      setError('Hội thoại giọng nói cần kết nối HTTPS hoặc localhost.');
      stopLive();
      return;
    }
    detachMedia();
    setError(null);
    setPhase('listening');
    setInterimText('');
    setStatusNote('Đang mở micro…');

    navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    }).then((stream) => {
      if (!mountedRef.current || session !== sessionRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      mediaStreamRef.current = stream;
      const { mimeType, ext } = pickRecorderMime();
      let mr: MediaRecorder;
      try {
        mr = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      } catch {
        mr = new MediaRecorder(stream);
      }
      mediaRecRef.current = mr;
      const chunks: Blob[] = [];
      let submitted = false;
      let heardSpeech = false;
      let speechFrames = 0;
      let lastLoudAt = Date.now();
      const startedAt = Date.now();

      const stopAndSubmit = (force = false) => {
        if (submitted || session !== sessionRef.current) return;
        if (!force && !heardSpeech) {
          detachMedia();
          setPhase('paused');
          setStatusNote('Chưa nghe thấy lời nói. Chạm Tiếp tục rồi nói câu hỏi.');
          return;
        }
        submitted = true;
        commitNowRef.current = null;
        if (vadRafRef.current) { cancelAnimationFrame(vadRafRef.current); vadRafRef.current = 0; }
        clearTimer();
        if (mr.state === 'recording') {
          try { mr.stop(); } catch { detachMedia(); }
        }
      };

      commitNowRef.current = () => stopAndSubmit(true);

      mr.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunks.push(ev.data);
      };
      mr.onerror = () => {
        if (session !== sessionRef.current) return;
        detachMedia();
        setPhase('paused');
        setStatusNote('Ghi âm bị gián đoạn. Chạm Tiếp tục để thử lại.');
      };
      mr.onstop = () => {
        const typeUsed = mr.mimeType || mimeType || 'audio/webm';
        // Release microphone tracks BEFORE STT/TTS so iOS switches audio back to full loudspeaker volume.
        if (vadRafRef.current) { cancelAnimationFrame(vadRafRef.current); vadRafRef.current = 0; }
        mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
        mediaStreamRef.current = null;
        mediaRecRef.current = null;
        const ctx = audioCtxRef.current;
        audioCtxRef.current = null;
        if (ctx) { void ctx.close().catch(() => {}); }
        if (mountedRef.current) {
          setServerMicLevel(0);
          setRecordingSpeech(false);
        }
        if (!mountedRef.current || session !== sessionRef.current || !submitted) return;
        const blob = new Blob(chunks, { type: typeUsed });
        if (blob.size < 256) {
          setPhase('paused');
          setStatusNote('Đoạn ghi âm quá ngắn. Chạm Tiếp tục để nói lại.');
          return;
        }
        setPhase('processing');
        setStatusNote('Đang nhận dạng giọng nói tiếng Việt…');
        const ctrl = new AbortController();
        sttAbortRef.current = ctrl;
        void api.stt(blob, `live.${ext}`, ctrl.signal)
          .then((res) => {
            if (!mountedRef.current || session !== sessionRef.current) return;
            sttAbortRef.current = null;
            if (!res.text) {
              setPhase('paused');
              setStatusNote('Chưa nghe rõ lời nói. Chạm Tiếp tục rồi nói câu hỏi.');
              return;
            }
            void handleFinalUtterance(session, res.text);
          })
          .catch((e) => {
            if (!mountedRef.current || session !== sessionRef.current) return;
            sttAbortRef.current = null;
            if (e instanceof DOMException && e.name === 'AbortError') return;
            setError(describeError(e, 'Không nhận dạng được giọng nói trên máy chủ.'));
            setPhase('paused');
            setStatusNote('Lỗi nhận dạng giọng nói. Chạm Tiếp tục để thử lại.');
          });
      };

      mr.start(250);
      setStatusNote('Đang nghe (Server AI) — nói xong tự gửi, hoặc bấm Gửi ngay');

      // Attach Web Audio VAD on the SAME MediaStream (zero mic contention on Android/iOS!)
      const AudioCtx = (window as unknown as { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext }).AudioContext
        || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (AudioCtx) {
        try {
          const ctx = new AudioCtx();
          audioCtxRef.current = ctx;
          if (ctx.state === 'suspended') { void ctx.resume().catch(() => {}); }
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256;
          const src = ctx.createMediaStreamSource(stream);
          src.connect(analyser);
          const data = new Uint8Array(analyser.frequencyBinCount);
          let lastEmit = 0;

          const tick = (now: number) => {
            if (!mountedRef.current || session !== sessionRef.current || submitted || mediaRecRef.current !== mr) return;
            const elapsed = Date.now() - startedAt;
            if (elapsed >= SERVER_MAX_RECORD_MS) {
              stopAndSubmit(true);
              return;
            }
            if (now - lastEmit >= 75) {
              lastEmit = now;
              analyser.getByteTimeDomainData(data);
              let sum = 0;
              for (let i = 0; i < data.length; i += 1) {
                const v = (data[i] - 128) / 128;
                sum += v * v;
              }
              const rms = Math.sqrt(sum / data.length);
              setServerMicLevel(Math.min(1, rms * 4.2));
              if (rms >= SERVER_VAD_SPEECH_RMS) {
                speechFrames += 1;
                lastLoudAt = Date.now();
                if (!heardSpeech && speechFrames >= 2) {
                  heardSpeech = true;
                  setRecordingSpeech(true);
                  setStatusNote('Đang ghi âm câu hỏi… (dừng nói tự gửi hoặc bấm Gửi ngay)');
                }
              } else if (heardSpeech && rms < SERVER_VAD_SILENCE_RMS && Date.now() - lastLoudAt >= SERVER_VAD_SILENCE_MS) {
                stopAndSubmit(false);
                return;
              } else if (!heardSpeech && elapsed >= SERVER_NO_SPEECH_TIMEOUT_MS) {
                stopAndSubmit(false);
                return;
              }
            }
            vadRafRef.current = requestAnimationFrame(tick);
          };
          vadRafRef.current = requestAnimationFrame(tick);
        } catch {
          // Fallback safety timer when AudioContext is unavailable
          timerRef.current = setTimeout(() => stopAndSubmit(true), SERVER_MAX_RECORD_MS);
        }
      } else {
        timerRef.current = setTimeout(() => stopAndSubmit(true), SERVER_MAX_RECORD_MS);
      }
    }).catch((err: unknown) => {
      if (!mountedRef.current || session !== sessionRef.current) return;
      detachMedia();
      const name = err instanceof DOMException ? err.name : '';
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        setError('Chưa được cấp quyền micro. Hãy cho phép micro trong trình duyệt rồi bật lại Hội thoại Live.');
        stopLive();
      } else {
        setError('Không mở được micro trên thiết bị. Hãy kiểm tra quyền micro rồi thử lại.');
        stopLive();
      }
    });
  }, [clearTimer, detachMedia, handleFinalUtterance, stopLive]);

  openMicRef.current = (session: number) => {
    if (!mountedRef.current || session !== sessionRef.current) return;
    if (!optsRef.current.canSend) {
      setPhase('paused');
      setStatusNote('Hội thoại đang tạm khóa — chờ sẵn sàng rồi bấm Tiếp tục.');
      return;
    }
    if (optsRef.current.activeEngine === 'server') {
      openServerMic(session);
      return;
    }

    const Ctor = getCtor();
    if (!Ctor) {
      setError('Trình duyệt này chưa hỗ trợ nhận dạng giọng nói. Hãy dùng Chrome, Safari hoặc bật nhận dạng máy chủ.');
      stopLive();
      return;
    }
    if (window.isSecureContext === false) {
      setError('Hội thoại giọng nói cần kết nối HTTPS hoặc localhost.');
      stopLive();
      return;
    }
    const prev = detachRec();
    try { prev?.abort(); } catch { /* ignore */ }

    let rec: RecognitionLike;
    try { rec = new Ctor(); } catch {
      setError('Không khởi động được dịch vụ nhận dạng giọng nói.');
      stopLive();
      return;
    }
    rec.lang = 'vi-VN';
    rec.interimResults = true;
    rec.continuous = false;
    let submitted = false;
    let latestTranscript = '';

    const isCurrent = () => mountedRef.current && session === sessionRef.current && recRef.current === rec;
    const commitUtterance = (text: string) => {
      if (submitted || !isCurrent()) return;
      const cleanText = text.trim();
      if (!cleanText) return;
      submitted = true;
      detachRec();
      try { rec.stop(); } catch { /* ignore */ }
      void handleFinalUtterance(session, cleanText);
    };
    commitNowRef.current = () => commitUtterance(latestTranscript);

    rec.onstart = () => {
      if (!isCurrent()) return;
      setPhase('listening');
      setInterimText('');
      setStatusNote('Đang nghe — hãy nói câu hỏi quy chế của bạn');
    };

    rec.onresult = (e) => {
      if (!isCurrent() || submitted) return;
      const parts: string[] = [];
      let allFinal = e.results.length > 0;
      for (let i = 0; i < e.results.length; i += 1) {
        parts.push(e.results[i][0].transcript.trim());
        allFinal = allFinal && e.results[i].isFinal;
      }
      const joined = dedupeSpeechParts(parts).slice(0, 4000);
      latestTranscript = joined;
      setInterimText(joined);
      clearSilenceTimer();
      if (allFinal && joined) {
        commitUtterance(joined);
      } else if (joined) {
        const words = joined.split(/\s+/).filter(Boolean).length;
        const waitMs = words >= 2 || joined.length >= 8 ? UTTERANCE_SILENCE_MS : SHORT_UTTERANCE_SILENCE_MS;
        silenceTimerRef.current = setTimeout(() => {
          silenceTimerRef.current = null;
          commitUtterance(latestTranscript);
        }, waitMs);
      }
    };

    rec.onerror = (e) => {
      if (!isCurrent()) return;
      if (e.error === 'aborted') return;
      detachRec();
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
        setError('Chưa được cấp quyền micro. Hãy cho phép micro trong trình duyệt rồi bật lại Hội thoại Live.');
        stopLive();
        return;
      }
      if (e.error === 'no-speech') {
        setPhase('paused');
        setInterimText('');
        setStatusNote('Chưa nghe thấy lời nói. Bấm Tiếp tục để nói câu hỏi tiếp theo.');
        return;
      }
      setPhase('paused');
      setStatusNote('Không nhận dạng được giọng nói lúc này. Bấm Tiếp tục để thử lại.');
    };

    rec.onend = () => {
      if (!isCurrent()) return;
      detachRec();
      if (submitted) return;
      if (latestTranscript.trim()) {
        submitted = true;
        void handleFinalUtterance(session, latestTranscript);
      } else if (phaseRef.current === 'listening') {
        setPhase('paused');
        setStatusNote('Micro tạm dừng. Bấm Tiếp tục để nói tiếp.');
      }
    };

    recRef.current = rec;
    setError(null);
    setPhase('listening');
    setStatusNote('Đang mở micro…');
    try { rec.start(); } catch {
      detachRec();
      setError('Không mở được micro. Kiểm tra thiết bị rồi thử lại.');
      stopLive();
    }
  };

  const startLive = useCallback(() => {
    if (!supported) {
      setError('Trình duyệt này chưa hỗ trợ micro/nhận dạng giọng nói. Hãy dùng Chrome, Safari hoặc kiểm tra quyền micro.');
      return;
    }
    if (!optsRef.current.canSend) return;
    // Unlock mobile HTMLAudioElement synchronously inside the user's tap!
    optsRef.current.speaker.unlock?.();
    sessionRef.current += 1;
    const session = sessionRef.current;
    clearTimer();
    optsRef.current.speaker.stop();
    setError(null);
    setTurnsCount(0);
    setInterimText('');
    openMicRef.current(session);
  }, [clearTimer, supported]);

  const bargeIn = useCallback(() => {
    if (phaseRef.current === 'off') return;
    optsRef.current.speaker.unlock?.();
    const session = sessionRef.current;
    clearTimer();
    optsRef.current.speaker.stop();
    echoGuardUntilRef.current = 0;
    openMicRef.current(session);
  }, [clearTimer]);

  const togglePause = useCallback(() => {
    if (phaseRef.current === 'off') return;
    const session = sessionRef.current;
    if (phaseRef.current === 'paused') {
      optsRef.current.speaker.unlock?.();
      openMicRef.current(session);
      return;
    }
    clearTimer();
    const rec = detachRec();
    try { rec?.abort(); } catch { /* ignore */ }
    detachMedia();
    optsRef.current.speaker.stop();
    setPhase('paused');
    setInterimText('');
    setStatusNote('Đã tạm dừng micro. Bấm Tiếp tục khi bạn muốn nói.');
  }, [clearTimer, detachMedia, detachRec]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      sessionRef.current += 1;
      clearTimer();
      const rec = detachRec();
      try { rec?.abort(); } catch { /* already ended */ }
      detachMedia();
    };
  }, [clearTimer, detachMedia, detachRec]);

  const clearError = useCallback(() => setError(null), []);
  const submitNow = useCallback(() => { commitNowRef.current?.(); }, []);

  return {
    supported,
    activeEngine,
    isMobile: mobile,
    micLevel: serverMicLevel,
    recordingSpeech,
    phase,
    active: phase !== 'off',
    interimText,
    statusNote,
    error,
    turnsCount,
    clearError,
    startLive,
    stopLive,
    bargeIn,
    togglePause,
    submitNow,
  };
}

export type LiveVoiceHandle = ReturnType<typeof useLiveVoice>;
