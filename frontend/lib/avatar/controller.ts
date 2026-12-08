/**
 * Avatar state machine + the mutable "performance" channel read every frame by the 3D rig.
 * React state is NOT used for per-frame values (visemes, amplitude) to avoid re-renders.
 */
import { create } from 'zustand';

export type AvatarState = 'IDLE' | 'LISTENING' | 'PROCESSING' | 'SPEAKING' | 'INTERRUPTED' | 'ERROR';
export type Expression = 'neutral' | 'warm' | 'attentive' | 'concern' | 'serious';

export const VISEMES = ['sil', 'PP', 'FF', 'TH', 'DD', 'kk', 'CH', 'SS', 'nn', 'RR', 'aa', 'E', 'I', 'O', 'U'] as const;
export type Viseme = (typeof VISEMES)[number];

const ALLOWED: Record<AvatarState, AvatarState[]> = {
  IDLE: ['LISTENING', 'PROCESSING', 'SPEAKING', 'ERROR'],
  LISTENING: ['PROCESSING', 'IDLE', 'SPEAKING', 'ERROR'],
  PROCESSING: ['SPEAKING', 'IDLE', 'LISTENING', 'ERROR'],
  SPEAKING: ['IDLE', 'LISTENING', 'INTERRUPTED', 'PROCESSING', 'ERROR'],
  INTERRUPTED: ['LISTENING', 'IDLE', 'PROCESSING', 'ERROR'],
  ERROR: ['IDLE', 'LISTENING', 'PROCESSING'],
};

/** Pure transition function (unit-tested). Same-state transitions are no-ops but allowed. */
export function canTransition(from: AvatarState, to: AvatarState) {
  return from === to || ALLOWED[from].includes(to);
}

interface AvatarStore {
  state: AvatarState;
  expression: Expression;
  history: { from: AvatarState; to: AvatarState; at: number; reason?: string }[];
  transition: (to: AvatarState, reason?: string) => boolean;
  setExpression: (e: Expression) => void;
  reset: () => void;
}

export const useAvatar = create<AvatarStore>((set, get) => ({
  state: 'IDLE',
  expression: 'warm',
  history: [],
  transition: (to, reason) => {
    const from = get().state;
    if (!canTransition(from, to)) {
      if (process.env.NODE_ENV !== 'production') console.warn(`[avatar] blocked ${from} → ${to}`);
      return false;
    }
    if (from !== to) set({ state: to, history: [...get().history.slice(-30), { from, to, at: performance.now(), reason }] });
    // INTERRUPTED is transient: settle into LISTENING
    if (to === 'INTERRUPTED') setTimeout(() => { if (get().state === 'INTERRUPTED') get().transition('LISTENING', 'interrupt-settle'); }, 450);
    return true;
  },
  setExpression: (expression) => set({ expression }),
  reset: () => set({ state: 'IDLE', expression: 'warm', history: [] }),
}));

/** Per-frame channel written by lip-sync / voice and read by the rig. */
export const performanceChannel = {
  visemes: Object.fromEntries(VISEMES.map((v) => [v, 0])) as Record<Viseme, number>,
  amplitude: 0, // 0..1 speech energy (jaw)
  userLevel: 0, // 0..1 microphone level while listening (drives nods / attention)
  lookAt: null as null | { x: number; y: number }, // normalised screen gaze target override
  emphasis: 0, // brief head nods on stressed words
  clear() {
    for (const v of VISEMES) this.visemes[v] = 0;
    this.amplitude = 0;
    this.emphasis = 0;
  },
};

if (typeof window !== 'undefined') {
  // exposed for automated browser tests
  (window as unknown as { __mvAvatar: unknown }).__mvAvatar = { get: () => useAvatar.getState(), channel: performanceChannel };
}
