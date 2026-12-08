'use client';
/**
 * Speech output with lip sync. Provider order:
 *   1. server TTS (/api/voice/speak, self-hosted engine) → Web Audio + analyser-driven visemes
 *   2. browser speechSynthesis (on-device voices)        → text-timed visemes re-anchored on word boundaries
 *   3. muted / no voice                                    → text-timed visemes only (captions carry the content)
 */
import { AnalyserLipSync, TimelinePlayer } from '@/lib/avatar/lipsync';
import { performanceChannel } from '@/lib/avatar/controller';

export type TtsEngine = 'server' | 'browser' | 'silent';
export interface SpeakOpts { lang: string; gender?: string; pitch?: number; rate?: number; muted?: boolean; serverAvailable?: boolean; voice?: string }
export interface Utterance { done: Promise<'ended' | 'stopped' | 'error'>; stop: () => void; engine: TtsEngine }

const BCP47: Record<string, string> = { fr: 'fr-FR', en: 'en-GB', ar: 'ar-SA', tn: 'ar-TN' };

let audioCtx: AudioContext | null = null;
export function getAudioContext() {
  if (!audioCtx) audioCtx = new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
  return audioCtx;
}

/** Must be called from a user gesture once, so later playback is allowed by autoplay policies. */
export function unlockAudio() {
  try {
    const ctx = getAudioContext();
    if (ctx.state === 'suspended') void ctx.resume();
    if ('speechSynthesis' in window) window.speechSynthesis.getVoices();
  } catch { /* no audio */ }
}

export function voicesFor(lang: string): SpeechSynthesisVoice[] {
  if (!('speechSynthesis' in window)) return [];
  const tag = (BCP47[lang] || lang).toLowerCase();
  const base = tag.split('-')[0];
  return window.speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase() === tag || v.lang.toLowerCase().startsWith(base));
}

function pickVoice(lang: string, gender?: string, preferred?: string): SpeechSynthesisVoice | undefined {
  const vs = voicesFor(lang);
  if (preferred) { const p = vs.find((v) => v.name === preferred); if (p) return p; }
  const female = /female|zira|hortense|julie|denise|amelie|hoda|salma|zariyah|sonia|libby|aria|jenny|natasha|eloise|lea|libya/i;
  const male = /male|david|paul|guy|henri|naayf|hamed|ryan|thomas|claude|george/i;
  const g = gender === 'male' ? male : gender === 'female' ? female : null;
  return (g && vs.find((v) => g.test(v.name) && !(gender === 'male' && /female/i.test(v.name)))) || vs.find((v) => v.localService) || vs[0];
}

export function browserTtsAvailable(lang: string) {
  return 'speechSynthesis' in window && voicesFor(lang).length > 0;
}

export function speak(text: string, o: SpeakOpts): Utterance {
  const clean = text.replace(/\s+/g, ' ').trim();
  if (o.muted || !clean) return silent(clean, o);
  if (o.serverAvailable) return serverSpeak(clean, o);
  if (browserTtsAvailable(o.lang)) return browserSpeak(clean, o);
  return silent(clean, o);
}

function silent(text: string, o: SpeakOpts): Utterance {
  const tl = new TimelinePlayer();
  tl.start(text, o.rate ?? 1, o.lang);
  let resolve!: (v: 'ended' | 'stopped') => void;
  const done = new Promise<'ended' | 'stopped'>((r) => (resolve = r));
  const timer = setTimeout(() => { tl.stop(); resolve('ended'); }, tl.duration + 150);
  return { engine: 'silent', done, stop: () => { clearTimeout(timer); tl.stop(); resolve('stopped'); } };
}

function browserSpeak(text: string, o: SpeakOpts): Utterance {
  const synth = window.speechSynthesis;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = BCP47[o.lang] || o.lang;
  const v = pickVoice(o.lang, o.gender, o.voice);
  if (v) u.voice = v;
  u.rate = o.rate ?? 1;
  u.pitch = o.pitch ?? 1;
  const tl = new TimelinePlayer();
  let settled = false;
  let resolve!: (v: 'ended' | 'stopped' | 'error') => void;
  const done = new Promise<'ended' | 'stopped' | 'error'>((r) => (resolve = r));
  const finish = (r: 'ended' | 'stopped' | 'error') => { if (settled) return; settled = true; tl.stop(); clearInterval(keepAlive); resolve(r); };
  u.onstart = () => tl.start(text, u.rate, o.lang);
  u.onboundary = (e) => { if (e.name === 'word' || e.name === undefined) tl.anchor(e.charIndex); };
  u.onend = () => finish('ended');
  u.onerror = (e) => finish(e.error === 'interrupted' || e.error === 'canceled' ? 'stopped' : 'error');
  // Chrome stops long utterances after ~15 s unless nudged
  const keepAlive = setInterval(() => { if (synth.speaking && !synth.paused) { synth.pause(); synth.resume(); } }, 10000);
  synth.speak(u);
  // safety net if the engine never fires onstart (no voices installed etc.)
  setTimeout(() => { if (!synth.speaking && !settled && !synth.pending) finish('error'); }, 2500);
  return { engine: 'browser', done, stop: () => { synth.cancel(); finish('stopped'); } };
}

function serverSpeak(text: string, o: SpeakOpts): Utterance {
  const ctrl = new AbortController();
  let src: AudioBufferSourceNode | null = null;
  let lip: AnalyserLipSync | null = null;
  let stopFallback: (() => void) | null = null;
  let resolve!: (v: 'ended' | 'stopped' | 'error') => void;
  let settled = false;
  const done = new Promise<'ended' | 'stopped' | 'error'>((r) => (resolve = r));
  const finish = (r: 'ended' | 'stopped' | 'error') => { if (settled) return; settled = true; lip?.stop(); performanceChannel.clear(); resolve(r); };
  (async () => {
    try {
      const res = await fetch('/api/voice/speak', {
        method: 'POST', credentials: 'same-origin', signal: ctrl.signal, headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: text.slice(0, 1200), language: o.lang, voice: o.voice }),
      });
      if (!res.ok) throw new Error(`tts ${res.status}`);
      const ctx = getAudioContext();
      const buf = await ctx.decodeAudioData(await res.arrayBuffer());
      if (settled) return;
      src = ctx.createBufferSource();
      src.buffer = buf;
      const analyser = ctx.createAnalyser();
      src.connect(analyser);
      analyser.connect(ctx.destination);
      lip = new AnalyserLipSync(analyser);
      lip.start();
      src.onended = () => finish('ended');
      src.start();
    } catch (e) {
      if ((e as Error).name === 'AbortError') return finish('stopped');
      // degrade to the browser voice for this utterance
      if (browserTtsAvailable(o.lang)) {
        const b = browserSpeak(text, o);
        b.done.then(finish);
        stopFallback = b.stop;
      } else finish('error');
    }
  })();
  return {
    engine: 'server', done,
    stop: () => { ctrl.abort(); try { src?.stop(); } catch { /* not started */ } stopFallback?.(); finish('stopped'); },
  };
}
