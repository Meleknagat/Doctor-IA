'use client';
/**
 * Energy-based voice activity detection with an adaptive noise floor.
 * Deliberately simple and dependency-free; tuned for close-talk microphones with echo cancellation on.
 * Emits speechstart / speechend with hangover so short pauses do not split an utterance.
 */
export interface VadOptions {
  minSpeechMs?: number; // must stay above threshold this long to count as speech
  hangoverMs?: number; // silence needed to end an utterance
  sensitivity?: number; // multiplier over noise floor
  onLevel?: (level: number) => void;
  onSpeechStart?: () => void;
  onSpeechEnd?: (durationMs: number) => void;
}

export class Vad {
  private analyser: AnalyserNode;
  private buf: Float32Array<ArrayBuffer>;
  private raf = 0;
  private floor = 0.008;
  private aboveSince = 0;
  private belowSince = 0;
  private speaking = false;
  private speechStart = 0;
  /** raised while the assistant is talking so its own voice (echo) is less likely to trigger barge-in */
  bargeInGuard = 1;
  enabled = true;

  constructor(ctx: AudioContext, source: MediaStreamAudioSourceNode, private o: VadOptions = {}) {
    this.analyser = ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    source.connect(this.analyser);
    this.buf = new Float32Array(this.analyser.fftSize);
  }

  start() {
    const minSpeech = this.o.minSpeechMs ?? 180;
    const hang = this.o.hangoverMs ?? 900;
    const tick = () => {
      this.analyser.getFloatTimeDomainData(this.buf);
      let sum = 0;
      for (let i = 0; i < this.buf.length; i++) sum += this.buf[i] * this.buf[i];
      const rms = Math.sqrt(sum / this.buf.length);
      const now = performance.now();
      // noise floor tracks quiet periods only
      if (!this.speaking) this.floor = this.floor * 0.995 + Math.min(rms, this.floor * 2) * 0.005;
      const threshold = Math.max(0.012, this.floor * (this.o.sensitivity ?? 3.2)) * this.bargeInGuard;
      const level = Math.min(1, rms / (threshold * 3));
      this.o.onLevel?.(level);
      if (this.enabled) {
        if (rms > threshold) {
          this.belowSince = 0;
          if (!this.aboveSince) this.aboveSince = now;
          if (!this.speaking && now - this.aboveSince > minSpeech) {
            this.speaking = true;
            this.speechStart = this.aboveSince;
            this.o.onSpeechStart?.();
          }
        } else {
          this.aboveSince = 0;
          if (this.speaking) {
            if (!this.belowSince) this.belowSince = now;
            if (now - this.belowSince > hang) {
              this.speaking = false;
              this.o.onSpeechEnd?.(now - this.speechStart);
            }
          }
        }
      }
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }

  reset() { this.speaking = false; this.aboveSince = 0; this.belowSince = 0; }
  get isSpeaking() { return this.speaking; }
  stop() { cancelAnimationFrame(this.raf); this.analyser.disconnect(); }
}
