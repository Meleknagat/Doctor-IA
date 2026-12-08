/**
 * Lip sync.
 *  1) Text → viseme timeline (works with speechSynthesis, which exposes no audio stream).
 *     Word boundary events re-anchor the timeline when the voice provides them.
 *  2) Audio analyser → visemes (for server TTS audio played through Web Audio).
 * Both write into performanceChannel; the rig smooths and applies them as blendshapes.
 */
import { performanceChannel, VISEMES, type Viseme } from './controller';

// ── grapheme → viseme (Latin, FR/EN approximations; Arabic letters) ──────────────
const DIGRAPHS: [RegExp, Viseme][] = [
  [/^(ch|sh|sch)/, 'CH'], [/^th/, 'TH'], [/^ph/, 'FF'], [/^(ou|oo|w)/, 'U'], [/^(au|eau|o)/, 'O'], [/^(ai|ei|é|è|ê|e)/, 'E'],
  [/^(qu|ck|c(?=[aou])|k|g(?=[aou])|q)/, 'kk'], [/^(gn|ng)/, 'nn'], [/^j/, 'CH'],
];
const SINGLE: Record<string, Viseme> = {
  a: 'aa', à: 'aa', â: 'aa', i: 'I', î: 'I', y: 'I', u: 'U', ù: 'U', û: 'U', b: 'PP', p: 'PP', m: 'PP', f: 'FF', v: 'FF',
  t: 'DD', d: 'DD', l: 'nn', n: 'nn', s: 'SS', z: 'SS', c: 'SS', x: 'kk', g: 'kk', r: 'RR', h: 'sil', ç: 'SS',
  // Arabic
  'ا': 'aa', 'أ': 'aa', 'إ': 'I', 'آ': 'aa', 'ى': 'aa', 'ة': 'aa', 'ب': 'PP', 'م': 'PP', 'ف': 'FF', 'و': 'U', 'ي': 'I',
  'ت': 'DD', 'د': 'DD', 'ط': 'DD', 'ض': 'DD', 'ث': 'TH', 'ذ': 'TH', 'ظ': 'TH', 'س': 'SS', 'ص': 'SS', 'ز': 'SS',
  'ش': 'CH', 'ج': 'CH', 'ك': 'kk', 'ق': 'kk', 'غ': 'kk', 'خ': 'kk', 'ل': 'nn', 'ن': 'nn', 'ر': 'RR', 'ه': 'sil', 'ح': 'aa', 'ع': 'aa', 'ء': 'sil',
};

export interface VisemeKey { t: number; v: Viseme; w: number }

export function textToVisemes(word: string): Viseme[] {
  const s = word.toLowerCase().normalize('NFC');
  const out: Viseme[] = [];
  let i = 0;
  while (i < s.length) {
    const rest = s.slice(i);
    const d = DIGRAPHS.find(([re]) => re.test(rest));
    if (d) {
      out.push(d[1]);
      i += (rest.match(d[0])?.[0].length) || 1;
      continue;
    }
    const v = SINGLE[s[i]];
    if (v) out.push(v);
    i += 1;
  }
  // collapse repeats so the mouth does not stutter
  return out.filter((v, k) => k === 0 || v !== out[k - 1]);
}

/** Build a timeline for a whole utterance. msPerChar is tuned per language & rate. */
export function buildTimeline(text: string, { msPerChar = 62, start = 0 } = {}): { keys: VisemeKey[]; words: { start: number; end: number; charIndex: number }[]; duration: number } {
  const keys: VisemeKey[] = [];
  const words: { start: number; end: number; charIndex: number }[] = [];
  let t = start;
  const re = /[\p{L}\p{N}']+|[.,;:!?،؟…]/gu;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    const tok = m[0];
    if (/^[.,;:!?،؟…]$/.test(tok)) {
      const pause = /[.!?؟…]/.test(tok) ? 320 : 160;
      keys.push({ t, v: 'sil', w: 1 });
      t += pause;
      continue;
    }
    const vis = textToVisemes(tok);
    const dur = Math.max(140, tok.length * msPerChar);
    const ws = t;
    vis.forEach((v, k) => {
      const vowel = v === 'aa' || v === 'E' || v === 'I' || v === 'O' || v === 'U';
      keys.push({ t: t + (k / Math.max(1, vis.length)) * dur, v, w: vowel ? 1 : 0.75 });
    });
    t += dur + 40;
    words.push({ start: ws, end: t, charIndex: m.index });
    keys.push({ t: t - 20, v: 'sil', w: 0.4 });
  }
  return { keys, words, duration: t };
}

/** Plays a timeline into the performance channel. Re-anchorable on word boundaries. */
export class TimelinePlayer {
  private keys: VisemeKey[] = [];
  private words: { start: number; end: number; charIndex: number }[] = [];
  private t0 = 0;
  private raf = 0;
  private running = false;
  duration = 0;

  start(text: string, rate = 1, lang = 'fr') {
    this.stop();
    const base = lang.startsWith('ar') ? 70 : lang.startsWith('en') ? 58 : 62;
    const tl = buildTimeline(text, { msPerChar: base / Math.max(0.5, rate) });
    this.keys = tl.keys;
    this.words = tl.words;
    this.duration = tl.duration;
    this.t0 = performance.now();
    this.running = true;
    const tick = () => {
      if (!this.running) return;
      this.apply(performance.now() - this.t0);
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }

  /** speechSynthesis boundary event: snap the clock to the word actually being spoken. */
  anchor(charIndex: number) {
    const w = this.words.find((x) => x.charIndex >= charIndex) ?? this.words[this.words.length - 1];
    if (!w) return;
    const now = performance.now() - this.t0;
    // only pull forward/back by a bounded amount to avoid jumps
    const delta = Math.max(-250, Math.min(250, w.start - now));
    this.t0 -= delta;
    performanceChannel.emphasis = 1;
  }

  private apply(t: number) {
    const ch = performanceChannel;
    for (const v of VISEMES) ch.visemes[v] *= 0.0;
    if (t > this.duration + 200) { ch.amplitude = 0; return; }
    // find surrounding keys and crossfade
    let i = 0;
    while (i < this.keys.length - 1 && this.keys[i + 1].t <= t) i++;
    const a = this.keys[i];
    const b = this.keys[i + 1];
    if (!a) return;
    const span = b ? Math.max(1, b.t - a.t) : 1;
    const f = b ? Math.min(1, Math.max(0, (t - a.t) / span)) : 0;
    const ease = f * f * (3 - 2 * f);
    ch.visemes[a.v] = Math.max(ch.visemes[a.v], a.w * (1 - ease));
    if (b) ch.visemes[b.v] = Math.max(ch.visemes[b.v], b.w * ease);
    const open = (ch.visemes.aa + ch.visemes.O * 0.8 + ch.visemes.E * 0.6 + ch.visemes.U * 0.4 + ch.visemes.I * 0.35);
    ch.amplitude = Math.min(1, open);
  }

  stop() {
    this.running = false;
    cancelAnimationFrame(this.raf);
    performanceChannel.clear();
  }
}

/** Audio-driven visemes for an AnalyserNode attached to TTS playback. */
export class AnalyserLipSync {
  private buf: Uint8Array<ArrayBuffer>;
  private freq: Uint8Array<ArrayBuffer>;
  private raf = 0;
  constructor(private analyser: AnalyserNode) {
    analyser.fftSize = 1024;
    analyser.smoothingTimeConstant = 0.5;
    this.buf = new Uint8Array(analyser.fftSize);
    this.freq = new Uint8Array(analyser.frequencyBinCount);
  }
  start() {
    const sr = this.analyser.context.sampleRate;
    const binHz = sr / this.analyser.fftSize;
    const tick = () => {
      this.analyser.getByteTimeDomainData(this.buf);
      let sum = 0;
      for (let i = 0; i < this.buf.length; i++) { const x = (this.buf[i] - 128) / 128; sum += x * x; }
      const rms = Math.sqrt(sum / this.buf.length);
      this.analyser.getByteFrequencyData(this.freq);
      let num = 0, den = 0;
      for (let i = 2; i < this.freq.length; i++) { num += i * binHz * this.freq[i]; den += this.freq[i]; }
      const centroid = den ? num / den : 0;
      const ch = performanceChannel;
      const amp = Math.min(1, rms * 5.5);
      for (const v of VISEMES) ch.visemes[v] = 0;
      if (amp < 0.04) ch.visemes.sil = 1;
      else if (centroid > 3200) { ch.visemes.SS = amp; ch.visemes.I = amp * 0.4; }
      else if (centroid > 2000) { ch.visemes.E = amp; ch.visemes.I = amp * 0.5; }
      else if (centroid > 1100) { ch.visemes.aa = amp; }
      else { ch.visemes.O = amp * 0.8; ch.visemes.U = amp * 0.5; }
      ch.amplitude = amp;
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }
  stop() {
    cancelAnimationFrame(this.raf);
    performanceChannel.clear();
  }
}
