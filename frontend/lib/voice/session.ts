'use client';
/**
 * Hands-free voice session: microphone → VAD → speech-to-text → callback, with barge-in.
 *  · server STT (self-hosted Whisper behind /api/voice/transcribe): PCM is captured with a pre-roll ring
 *    buffer, encoded as 16 kHz WAV per utterance and discarded after transcription (never stored).
 *  · browser STT (Web Speech API): only with the user's explicit "browser_stt" consent, as the vendor may process audio.
 * The VAD runs in both modes: it drives barge-in (user talks over the assistant) and the listening animation.
 */
import { getAudioContext } from './tts';
import { Vad } from './vad';

export type SttEngine = 'server' | 'browser' | 'none';
export type VoiceError = 'mic_denied' | 'mic_unavailable' | 'stt_unavailable' | 'stt_failed' | 'no_speech';

interface Opts {
  lang: string;
  serverStt: boolean;
  browserSttAllowed: boolean;
  onTranscript: (text: string, meta: { engine: SttEngine; durationMs?: number; language?: string }) => void;
  onInterim?: (text: string) => void;
  onSpeechStart?: () => void;
  onBargeIn?: () => void;
  onLevel?: (l: number) => void;
  onError?: (e: VoiceError) => void;
  onBusy?: (busy: boolean) => void;
}

const BCP47: Record<string, string> = { fr: 'fr-FR', en: 'en-US', ar: 'ar-TN', tn: 'ar-TN' };

type SR = {
  lang: string; continuous: boolean; interimResults: boolean; maxAlternatives: number; start(): void; stop(): void; abort(): void;
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null; onend: (() => void) | null;
};

export function browserSttSupported() {
  const w = window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown };
  return !!(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function pickEngine(serverStt: boolean, browserAllowed: boolean): SttEngine {
  if (serverStt) return 'server';
  if (browserAllowed && browserSttSupported()) return 'browser';
  return 'none';
}

/** Same-origin static module (public/worklets), so a strict script-src CSP allows it. */
const WORKLET_URL = '/worklets/pcm-tap.js';

export class VoiceSession {
  engine: SttEngine;
  private stream: MediaStream | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private vad: Vad | null = null;
  private tap: AudioWorkletNode | null = null;
  private pre: Float32Array[] = [];
  private rec: Float32Array[] = [];
  private capturing = false;
  private assistantSpeaking = false;
  private paused = false;
  private sr: SR | null = null;
  private srWanted = false;
  private sampleRate = 48000;
  active = false;

  constructor(private o: Opts) {
    this.engine = pickEngine(o.serverStt, o.browserSttAllowed);
  }

  async start() {
    if (this.engine === 'none') { this.o.onError?.('stt_unavailable'); return false; }
    if (!navigator.mediaDevices?.getUserMedia) { this.o.onError?.('mic_unavailable'); return false; }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    } catch (e) {
      this.o.onError?.((e as Error).name === 'NotAllowedError' ? 'mic_denied' : 'mic_unavailable');
      return false;
    }
    const ctx = getAudioContext();
    if (ctx.state === 'suspended') await ctx.resume();
    this.sampleRate = ctx.sampleRate;
    this.source = ctx.createMediaStreamSource(this.stream);
    this.vad = new Vad(ctx, this.source, {
      onLevel: (l) => this.o.onLevel?.(l),
      onSpeechStart: () => this.handleSpeechStart(),
      onSpeechEnd: (ms) => this.handleSpeechEnd(ms),
      hangoverMs: 850,
    });
    this.vad.start();
    if (this.engine === 'server') {
      await ctx.audioWorklet.addModule(WORKLET_URL);
      this.tap = new AudioWorkletNode(ctx, 'mv-tap');
      this.tap.port.onmessage = (e) => this.onPcm(e.data as Float32Array);
      this.source.connect(this.tap);
      // keep the node pulled without making it audible
      const mute = ctx.createGain();
      mute.gain.value = 0;
      this.tap.connect(mute).connect(ctx.destination);
    } else {
      this.startBrowserRecognition();
    }
    this.active = true;
    return true;
  }

  /** The assistant started/stopped talking: raise the VAD threshold (echo) and pause browser recognition. */
  setAssistantSpeaking(on: boolean) {
    this.assistantSpeaking = on;
    if (this.vad) this.vad.bargeInGuard = on ? 2.2 : 1;
    if (this.engine === 'browser') {
      if (on) this.stopBrowserRecognition();
      else if (!this.paused) this.startBrowserRecognition();
    }
  }

  /** While the backend is processing a turn we do not capture a new utterance. */
  setPaused(p: boolean) {
    this.paused = p;
    if (this.engine === 'browser') { if (p) this.stopBrowserRecognition(); else if (!this.assistantSpeaking) this.startBrowserRecognition(); }
    if (p) { this.capturing = false; this.rec = []; this.vad?.reset(); }
  }

  private handleSpeechStart() {
    if (this.assistantSpeaking) {
      this.o.onBargeIn?.();
      this.setAssistantSpeaking(false);
    }
    if (this.paused) return;
    this.o.onSpeechStart?.();
    if (this.engine === 'server') {
      this.capturing = true;
      this.rec = [...this.pre]; // pre-roll keeps the first syllable
    }
  }

  private async handleSpeechEnd(ms: number) {
    if (this.engine !== 'server' || !this.capturing) return;
    this.capturing = false;
    const chunks = this.rec;
    this.rec = [];
    if (ms < 350) return; // cough / click
    const wav = encodeWav(chunks, this.sampleRate, 16000);
    this.o.onBusy?.(true);
    try {
      const fd = new FormData();
      fd.append('file', new Blob([wav], { type: 'audio/wav' }), 'utterance.wav');
      if (this.o.lang && this.o.lang !== 'auto') fd.append('language', this.o.lang === 'tn' ? 'ar' : this.o.lang);
      const res = await fetch('/api/voice/transcribe', { method: 'POST', body: fd, credentials: 'same-origin' });
      if (!res.ok) throw new Error(String(res.status));
      const out = (await res.json()) as { text: string; language?: string };
      if (out.text?.trim()) this.o.onTranscript(out.text.trim(), { engine: 'server', durationMs: ms, language: out.language });
      else this.o.onError?.('no_speech');
    } catch {
      this.o.onError?.('stt_failed');
    } finally {
      this.o.onBusy?.(false);
    }
  }

  private onPcm(chunk: Float32Array) {
    if (this.capturing) this.rec.push(chunk);
    this.pre.push(chunk);
    // ~0.4 s pre-roll at 128-sample render quanta
    const max = Math.ceil((this.sampleRate * 0.4) / 128);
    if (this.pre.length > max) this.pre.splice(0, this.pre.length - max);
  }

  private startBrowserRecognition() {
    this.srWanted = true;
    if (this.sr) return;
    const w = window as unknown as { SpeechRecognition?: new () => SR; webkitSpeechRecognition?: new () => SR };
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Ctor) return;
    const sr = new Ctor();
    sr.lang = BCP47[this.o.lang] || 'fr-FR';
    sr.continuous = true;
    sr.interimResults = true;
    sr.maxAlternatives = 1;
    sr.onresult = (e) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) {
          const text = r[0].transcript.trim();
          if (text && !this.paused) this.o.onTranscript(text, { engine: 'browser' });
        } else interim += r[0].transcript;
      }
      if (interim) this.o.onInterim?.(interim);
    };
    sr.onerror = (e) => {
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { this.o.onError?.('mic_denied'); this.srWanted = false; }
      else if (e.error === 'network' || e.error === 'language-not-supported') { this.o.onError?.('stt_failed'); this.srWanted = false; }
    };
    sr.onend = () => {
      this.sr = null;
      if (this.srWanted && this.active) setTimeout(() => this.startBrowserRecognition(), 250); // Chrome ends sessions periodically
    };
    try { sr.start(); this.sr = sr; } catch { /* already started */ }
  }

  private stopBrowserRecognition() {
    this.srWanted = false;
    try { this.sr?.abort(); } catch { /* ignore */ }
    this.sr = null;
  }

  stop() {
    this.active = false;
    this.stopBrowserRecognition();
    this.vad?.stop();
    try { this.tap?.disconnect(); this.source?.disconnect(); } catch { /* ignore */ }
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.o.onLevel?.(0);
  }
}

/** Downsample float PCM and encode 16-bit mono WAV. */
export function encodeWav(chunks: Float32Array[], inRate: number, outRate: number): ArrayBuffer {
  const len = chunks.reduce((n, c) => n + c.length, 0);
  const pcm = new Float32Array(len);
  let o = 0;
  for (const c of chunks) { pcm.set(c, o); o += c.length; }
  const ratio = inRate / outRate;
  const outLen = Math.floor(pcm.length / ratio);
  const out = new Int16Array(outLen);
  for (let i = 0; i < outLen; i++) {
    // box-filter average over the decimation window (cheap anti-alias)
    const a = Math.floor(i * ratio), b = Math.min(pcm.length, Math.floor((i + 1) * ratio));
    let s = 0;
    for (let k = a; k < b; k++) s += pcm[k];
    const v = Math.max(-1, Math.min(1, s / Math.max(1, b - a)));
    out[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  const buf = new ArrayBuffer(44 + out.length * 2);
  const dv = new DataView(buf);
  const w = (p: number, s: string) => { for (let i = 0; i < s.length; i++) dv.setUint8(p + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); dv.setUint32(4, 36 + out.length * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true); dv.setUint32(24, outRate, true);
  dv.setUint32(28, outRate * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); w(36, 'data'); dv.setUint32(40, out.length * 2, true);
  new Int16Array(buf, 44).set(out);
  return buf;
}
