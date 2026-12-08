'use client';
/**
 * Rigged, blendshape-driven digital human (Microsoft Rocketbox, MIT) — not a picture.
 * Procedural performance layered on the bind pose:
 *   breathing · weight shift · arm rest pose · head motion & nods · eye saccades + gaze · blinks
 *   · expressions (ARKit shapes) · visemes (15 Oculus-style shapes) from the lip-sync channel.
 * Behaviour is selected by the avatar state machine (IDLE/LISTENING/PROCESSING/SPEAKING/INTERRUPTED/ERROR).
 */
import { useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { useGLTF, useTexture } from '@react-three/drei';
import * as THREE from 'three';
import { clone as skeletonClone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { performanceChannel, useAvatar, VISEMES, type AvatarState, type Expression } from '@/lib/avatar/controller';

export type AvatarId = 'nour' | 'adam' | 'lina';
export const AVATAR_BY_PERSONA: Record<string, AvatarId> = { nour: 'nour', adam: 'adam', lina: 'lina' };

const TEX = (id: AvatarId) => {
  const base = `/avatars/${id}`;
  const t: Record<string, string> = {
    head: `${base}/head_color.webp`, headN: `${base}/head_normal.webp`, body: `${base}/body_color.webp`, bodyN: `${base}/body_normal.webp`, opacity: `${base}/opacity_color.webp`,
  };
  if (id === 'nour') t.steto = `${base}/stetoskop_color.webp`;
  return t;
};

// expression → ARKit blendshape targets
const EXPRESSIONS: Record<Expression, Record<string, number>> = {
  neutral: {},
  warm: { mouthSmileLeft: 0.22, mouthSmileRight: 0.22, cheekSquintLeft: 0.12, cheekSquintRight: 0.12 },
  attentive: { browInnerUp: 0.18, eyeWideLeft: 0.08, eyeWideRight: 0.08, mouthSmileLeft: 0.08, mouthSmileRight: 0.08 },
  concern: { browInnerUp: 0.55, browDownLeft: 0.08, browDownRight: 0.08, mouthFrownLeft: 0.12, mouthFrownRight: 0.12, mouthPressLeft: 0.15, mouthPressRight: 0.15 },
  serious: { browDownLeft: 0.22, browDownRight: 0.22, mouthPressLeft: 0.25, mouthPressRight: 0.25 },
};
const STATE_EXPR: Partial<Record<AvatarState, Expression>> = { LISTENING: 'attentive', PROCESSING: 'neutral', ERROR: 'concern' };

type BoneSet = Record<string, { bone: THREE.Bone; rest: THREE.Quaternion }>;
const BONES = ['Bip01_Spine1', 'Bip01_Spine2', 'Bip01_Neck', 'Bip01_Head', 'Bip01_L_UpperArm', 'Bip01_R_UpperArm', 'Bip01_L_Forearm', 'Bip01_R_Forearm',
  'Bip01_L_Hand', 'Bip01_R_Hand', 'Bip01_LEye', 'Bip01_REye', 'Bip01_Pelvis', 'Bip01_L_Clavicle', 'Bip01_R_Clavicle'];

const _q = new THREE.Quaternion();
const _e = new THREE.Euler();
function pose(b: BoneSet, name: string, x: number, y: number, z: number) {
  const s = b[name];
  if (!s) return;
  _e.set(x, y, z, 'XYZ');
  _q.setFromEuler(_e);
  s.bone.quaternion.copy(s.rest).multiply(_q);
}

const damp = THREE.MathUtils.damp;
// smooth value noise (deterministic, cheap)
const noise = (t: number, seed: number) => Math.sin(t * 0.73 + seed) * 0.5 + Math.sin(t * 1.37 + seed * 2.1) * 0.3 + Math.sin(t * 2.11 + seed * 0.7) * 0.2;

export function DoctorAvatar({ id, position = [0, 0, 0], rotationY = 0, lookAtCamera = true, onReady }: {
  id: AvatarId; position?: [number, number, number]; rotationY?: number; lookAtCamera?: boolean; onReady?: () => void;
}) {
  const gltf = useGLTF(`/avatars/${id}/${id}.glb`);
  const maps = useTexture(TEX(id));
  const camera = useThree((s) => s.camera);

  const { root, bones, morphMeshes } = useMemo(() => {
    const root = skeletonClone(gltf.scene) as THREE.Object3D;
    Object.values(maps).forEach((t) => { t.anisotropy = 4; });
    for (const k of ['head', 'body', 'opacity', 'steto']) if (maps[k]) maps[k].colorSpace = THREE.SRGBColorSpace;
    const morphMeshes: THREE.SkinnedMesh[] = [];
    root.traverse((o) => {
      const m = o as THREE.SkinnedMesh;
      if (!m.isSkinnedMesh) return;
      m.frustumCulled = false; // skinned bounds are bind-pose bounds
      m.castShadow = true;
      const name = (m.material as THREE.Material).name;
      let mat: THREE.Material;
      if (name === 'head') mat = new THREE.MeshStandardMaterial({ name, map: maps.head, normalMap: maps.headN, roughness: 0.62, metalness: 0, normalScale: new THREE.Vector2(0.8, 0.8) });
      else if (name === 'opacity') mat = new THREE.MeshStandardMaterial({ name, map: maps.opacity, alphaTest: 0.42, transparent: false, side: THREE.DoubleSide, roughness: 0.7 });
      else if (name === 'stetoskop' && maps.steto) mat = new THREE.MeshStandardMaterial({ name, map: maps.steto, roughness: 0.35, metalness: 0.4 });
      else mat = new THREE.MeshStandardMaterial({ name, map: maps.body, normalMap: maps.bodyN, roughness: 0.78, metalness: 0 });
      m.material = mat;
      if (m.morphTargetDictionary && Object.keys(m.morphTargetDictionary).length) morphMeshes.push(m);
    });
    const bones: BoneSet = {};
    for (const n of BONES) {
      const b = root.getObjectByName(n) as THREE.Bone | undefined;
      if (b) bones[n] = { bone: b, rest: b.quaternion.clone() };
    }
    return { root, bones, morphMeshes };
  }, [gltf.scene, maps]);

  useEffect(() => { onReady?.(); }, [root, onReady]);

  // per-frame state
  const st = useRef({
    blinkT: 2 + Math.random() * 2, blink: 0, blinkPhase: 0, doubleBlink: false,
    sacc: { x: 0, y: 0, tx: 0, ty: 0, next: 0.5 },
    weights: {} as Record<string, number>, nod: 0, nodV: 0, headTilt: 0, processingLook: 0,
    seed: Math.random() * 100,
  });
  const headWorld = useMemo(() => new THREE.Vector3(), []);
  const toCam = useMemo(() => new THREE.Vector3(), []);
  const invQ = useMemo(() => new THREE.Quaternion(), []);

  useFrame((_, rawDt) => {
    const dt = Math.min(rawDt, 0.05);
    const t = performance.now() / 1000;
    const s = st.current;
    const { state, expression } = useAvatar.getState();
    const ch = performanceChannel;
    const speaking = state === 'SPEAKING';
    const listening = state === 'LISTENING';
    const processing = state === 'PROCESSING';

    // ── body: breathing + weight shift ─────────────────────────────
    const breath = Math.sin(t * (speaking ? 1.6 : 1.15) * Math.PI * 0.5);
    const sway = noise(t * 0.35, s.seed);
    pose(bones, 'Bip01_Pelvis', 0, 0, sway * 0.012);
    pose(bones, 'Bip01_Spine1', 0, sway * 0.02, breath * 0.006);
    pose(bones, 'Bip01_Spine2', 0, 0, -breath * 0.012 - (listening ? 0.03 : 0));
    pose(bones, 'Bip01_L_Clavicle', 0, 0, breath * 0.01);
    pose(bones, 'Bip01_R_Clavicle', 0, 0, -breath * 0.01);

    // arms: from the A-pose down to a relaxed rest; small gesture while speaking
    const gest = speaking ? ch.amplitude * 0.06 + noise(t * 0.9, s.seed + 3) * 0.04 : 0;
    pose(bones, 'Bip01_L_UpperArm', 0.12, 0.78 + breath * 0.008, -0.12 - gest);
    pose(bones, 'Bip01_R_UpperArm', -0.12, -0.78 - breath * 0.008, -0.12 - gest);
    pose(bones, 'Bip01_L_Forearm', 0, 0, -0.32 - gest * 2.5);
    pose(bones, 'Bip01_R_Forearm', 0, 0, -0.32 - gest * 2.5);
    pose(bones, 'Bip01_L_Hand', 0.25, 0, 0.05);
    pose(bones, 'Bip01_R_Hand', -0.25, 0, 0.05);

    // ── head ───────────────────────────────────────────────────────
    // nod impulses: user speaking (back-channel), emphasis while speaking
    if (listening && ch.userLevel > 0.35 && Math.random() < dt * 0.9) s.nodV += 0.9;
    if (speaking && ch.emphasis > 0.5) { s.nodV += 0.55; ch.emphasis = 0; }
    s.nodV += (-s.nod * 38 - s.nodV * 7.5) * dt;
    s.nod += s.nodV * dt;
    s.processingLook = damp(s.processingLook, processing ? 1 : 0, 3, dt);
    s.headTilt = damp(s.headTilt, listening ? 0.07 : 0, 2.5, dt);

    // aim at camera (yaw/pitch in the head's parent space), clamped
    let yaw = 0, pitch = 0;
    if (lookAtCamera && bones.Bip01_Head) {
      bones.Bip01_Head.bone.getWorldPosition(headWorld);
      toCam.copy(camera.position).sub(headWorld);
      root.getWorldQuaternion(invQ).invert();
      toCam.applyQuaternion(invQ).normalize();
      yaw = THREE.MathUtils.clamp(Math.atan2(toCam.x, toCam.z), -0.5, 0.5);
      pitch = THREE.MathUtils.clamp(Math.asin(toCam.y), -0.3, 0.3);
    }
    const idleHead = noise(t * 0.5, s.seed + 1);
    const hx = yaw * 0.6 + idleHead * 0.05 - s.processingLook * 0.18; // turn (local X = up axis)
    const hz = -pitch * 0.55 + s.nod * 0.08 + noise(t * 0.6, s.seed + 2) * 0.02 + s.processingLook * 0.06 + (speaking ? ch.amplitude * 0.03 : 0); // nod
    const hy = s.headTilt + noise(t * 0.4, s.seed + 5) * 0.025; // roll
    pose(bones, 'Bip01_Neck', hx * 0.35, hy * 0.3, hz * 0.35);
    pose(bones, 'Bip01_Head', hx * 0.65, hy * 0.7, hz * 0.65);

    // ── eyes: gaze at camera + micro-saccades; look away while thinking ──
    s.sacc.next -= dt;
    if (s.sacc.next <= 0) {
      const away = processing ? 1 : 0;
      s.sacc.tx = (Math.random() - 0.5) * (0.06 + away * 0.25) + away * 0.18;
      s.sacc.ty = (Math.random() - 0.5) * 0.05 + away * 0.12;
      s.sacc.next = processing ? 0.6 + Math.random() * 0.8 : 0.4 + Math.random() * 2.2;
    }
    s.sacc.x = damp(s.sacc.x, s.sacc.tx, 30, dt);
    s.sacc.y = damp(s.sacc.y, s.sacc.ty, 30, dt);
    const eyeYaw = THREE.MathUtils.clamp(yaw * 0.4 + s.sacc.x, -0.35, 0.35);
    const eyePitch = THREE.MathUtils.clamp(pitch * 0.35 + s.sacc.y, -0.25, 0.25); // + = look up
    pose(bones, 'Bip01_LEye', 0, -eyeYaw, -eyePitch);
    pose(bones, 'Bip01_REye', 0, -eyeYaw, -eyePitch);

    // ── blinks ─────────────────────────────────────────────────────
    s.blinkT -= dt;
    if (s.blinkT <= 0 && s.blinkPhase === 0) { s.blinkPhase = 1; s.doubleBlink = Math.random() < 0.15; }
    if (s.blinkPhase === 1) { s.blink += dt / 0.07; if (s.blink >= 1) { s.blink = 1; s.blinkPhase = 2; } }
    else if (s.blinkPhase === 2) {
      s.blink -= dt / 0.11;
      if (s.blink <= 0) {
        s.blink = 0; s.blinkPhase = 0;
        if (s.doubleBlink) { s.doubleBlink = false; s.blinkT = 0.12; } else s.blinkT = (speaking ? 1.8 : 2.6) + Math.random() * 3.2;
      }
    }

    // ── blendshape targets ─────────────────────────────────────────
    const target: Record<string, number> = {};
    const expr = STATE_EXPR[state] ?? expression;
    for (const [k, v] of Object.entries(EXPRESSIONS[expr])) target[k] = v * (speaking ? 0.6 : 1);
    target.eyeBlinkLeft = Math.max(target.eyeBlinkLeft ?? 0, s.blink);
    target.eyeBlinkRight = Math.max(target.eyeBlinkRight ?? 0, s.blink);
    if (processing) { target.eyeSquintLeft = 0.12; target.eyeSquintRight = 0.12; target.mouthPressLeft = 0.18; target.mouthPressRight = 0.18; }
    if (speaking || ch.amplitude > 0) {
      for (const v of VISEMES) target[`viseme_${v}`] = ch.visemes[v] * 0.85;
      target.jawOpen = Math.max(target.jawOpen ?? 0, ch.amplitude * 0.18);
    }

    const w = s.weights;
    const keys = new Set([...Object.keys(w), ...Object.keys(target)]);
    for (const k of keys) {
      const speed = k.startsWith('viseme_') || k === 'jawOpen' ? 28 : k.startsWith('eyeBlink') ? 60 : 6;
      w[k] = damp(w[k] ?? 0, target[k] ?? 0, speed, dt);
    }
    for (const m of morphMeshes) {
      const dict = m.morphTargetDictionary!;
      const inf = m.morphTargetInfluences!;
      for (const k in w) { const i = dict[k]; if (i !== undefined) inf[i] = w[k]; }
    }
  });

  return <primitive object={root} position={position} rotation={[0, rotationY, 0]} scale={0.01} />;
}

export function preloadAvatar(id: AvatarId) {
  useGLTF.preload(`/avatars/${id}/${id}.glb`);
  Object.values(TEX(id)).forEach((u) => useTexture.preload(u));
}
