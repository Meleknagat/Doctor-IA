'use client';
/**
 * The MEDVERSE clinic: a reception and a consultation room joined by a doorway.
 * All architecture is procedural (no downloaded scene assets); the only external model is the avatar.
 * Camera moves between rooms with an eased dolly ("cinematic transition"), or cuts when motion is reduced.
 */
import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { ContactShadows, Environment, Lightformer, RoundedBox } from '@react-three/drei';
import * as THREE from 'three';
import { DoctorAvatar, type AvatarId } from './DoctorAvatar';

export type ClinicPhase = 'reception' | 'transition' | 'consultation';
export type RenderQuality = 'high' | 'low';

const C = {
  plaster: '#cbdced', plasterDark: '#a9c2d9', navy: '#102a43', navy2: '#1b4567', clay: '#39a9c1', oak: '#52728f', oakDark: '#355570',
  floor: '#7898b5', linen: '#f2f8fd', steel: '#7895ae', leaf: '#328b91', leafDark: '#246a78',
};

const SHOTS = {
  reception: { pos: new THREE.Vector3(0.28, 1.58, 0.05), look: new THREE.Vector3(0, 1.43, -1.95) },
  door: { pos: new THREE.Vector3(3.6, 1.6, 0.6), look: new THREE.Vector3(7, 1.45, -1.4) },
  consultation: { pos: new THREE.Vector3(7.12, 1.58, 0.35), look: new THREE.Vector3(7, 1.5, -1.4) },
};
export const DOCTOR_SPOT = { reception: [0, 0, -1.95] as [number, number, number], consultation: [7, 0, -1.4] as [number, number, number] };

function CameraDirector({ phase, reducedMotion, onArrive }: { phase: ClinicPhase; reducedMotion: boolean; onArrive?: () => void }) {
  const { camera, size } = useThree();
  const look = useRef(SHOTS.reception.look.clone());
  const prog = useRef(0);
  const arrived = useRef(false);
  const curve = useMemo(() => new THREE.CatmullRomCurve3([SHOTS.reception.pos, new THREE.Vector3(1.6, 1.62, 0.9), SHOTS.door.pos, SHOTS.consultation.pos]), []);
  const lookCurve = useMemo(() => new THREE.CatmullRomCurve3([SHOTS.reception.look, new THREE.Vector3(3.5, 1.45, -1.6), SHOTS.door.look, SHOTS.consultation.look]), []);

  useEffect(() => {
    arrived.current = false;
    if (phase === 'reception') { prog.current = 0; camera.position.copy(SHOTS.reception.pos); look.current.copy(SHOTS.reception.look); }
    if (phase === 'consultation' || (phase === 'transition' && reducedMotion)) prog.current = 1;
  }, [phase, reducedMotion, camera]);

  useFrame((_, dt) => {
    const narrow = size.width < size.height; // portrait: step back so the face stays framed
    if (phase === 'transition' && !reducedMotion) {
      prog.current = Math.min(1, prog.current + dt / 3.2);
    }
    const p = prog.current;
    const e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; // easeInOutCubic
    if (phase === 'reception') {
      const drift = Math.sin(performance.now() / 4000) * 0.04;
      camera.position.lerp(new THREE.Vector3(SHOTS.reception.pos.x + drift, SHOTS.reception.pos.y, SHOTS.reception.pos.z + (narrow ? 0.45 : 0)), 1 - Math.exp(-dt * 2));
      look.current.lerp(SHOTS.reception.look, 1 - Math.exp(-dt * 3));
    } else {
      const pos = curve.getPoint(e);
      if (narrow && p >= 1) pos.z += 0.55;
      camera.position.copy(pos);
      look.current.copy(lookCurve.getPoint(e));
      if (p >= 1 && !arrived.current) { arrived.current = true; onArrive?.(); }
    }
    camera.lookAt(look.current);
  });
  return null;
}

function Plant({ position, scale = 1 }: { position: [number, number, number]; scale?: number }) {
  const leaves = useMemo(() => Array.from({ length: 9 }, (_, i) => ({
    p: [Math.sin(i * 2.4) * 0.16, 0.55 + (i % 3) * 0.16, Math.cos(i * 2.4) * 0.16] as [number, number, number],
    s: 0.16 + (i % 4) * 0.03, c: i % 2 ? C.leaf : C.leafDark,
  })), []);
  return (
    <group position={position} scale={scale}>
      <mesh position={[0, 0.2, 0]} castShadow><cylinderGeometry args={[0.17, 0.13, 0.4, 24]} /><meshStandardMaterial color={C.plasterDark} roughness={0.9} /></mesh>
      {leaves.map((l, i) => <mesh key={i} position={l.p} castShadow><sphereGeometry args={[l.s, 12, 10]} /><meshStandardMaterial color={l.c} roughness={0.85} /></mesh>)}
    </group>
  );
}

function Chair({ position, rotation = 0 }: { position: [number, number, number]; rotation?: number }) {
  return (
    <group position={position} rotation={[0, rotation, 0]}>
      <RoundedBox args={[0.5, 0.08, 0.48]} radius={0.03} position={[0, 0.46, 0]} castShadow><meshStandardMaterial color={C.linen} roughness={0.9} /></RoundedBox>
      <RoundedBox args={[0.5, 0.45, 0.06]} radius={0.03} position={[0, 0.72, -0.22]} castShadow><meshStandardMaterial color={C.linen} roughness={0.9} /></RoundedBox>
      {[[-0.21, -0.19], [0.21, -0.19], [-0.21, 0.19], [0.21, 0.19]].map(([x, z], i) => (
        <mesh key={i} position={[x, 0.21, z]}><cylinderGeometry args={[0.015, 0.015, 0.42]} /><meshStandardMaterial color={C.oakDark} /></mesh>
      ))}
    </group>
  );
}

/** Wall display in the consultation room: a calm, abstract body silhouette with a pulse line. */
function WallDisplay({ position }: { position: [number, number, number] }) {
  const line = useRef<THREE.Mesh>(null);
  const tex = useMemo(() => {
    const c = document.createElement('canvas');
    c.width = 512; c.height = 320;
    const g = c.getContext('2d')!;
    g.fillStyle = C.navy; g.fillRect(0, 0, 512, 320);
    g.strokeStyle = 'rgba(235,247,255,0.08)';
    for (let x = 0; x < 512; x += 32) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 320); g.stroke(); }
    for (let y = 0; y < 320; y += 32) { g.beginPath(); g.moveTo(0, y); g.lineTo(512, y); g.stroke(); }
    g.strokeStyle = 'rgba(235,247,255,0.55)'; g.lineWidth = 2;
    g.beginPath(); g.arc(150, 70, 22, 0, Math.PI * 2); g.stroke();
    g.beginPath(); g.moveTo(150, 92); g.lineTo(150, 200); g.moveTo(110, 120); g.lineTo(190, 120); g.moveTo(150, 200); g.lineTo(125, 280); g.moveTo(150, 200); g.lineTo(175, 280); g.stroke();
    g.fillStyle = C.clay; g.beginPath(); g.arc(150, 140, 7, 0, Math.PI * 2); g.fill();
    g.font = '500 15px ui-monospace, monospace'; g.fillStyle = 'rgba(235,247,255,0.6)';
    g.fillText('MEDVERSE · CONSULTATION', 250, 60);
    g.fillStyle = 'rgba(235,247,255,0.35)'; g.fillText('structured interview', 250, 86); g.fillText('safety rules · active', 250, 108);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }, []);
  useFrame(() => { if (line.current) line.current.position.x = -0.35 + ((performance.now() / 2600) % 1) * 1.05; });
  return (
    <group position={position}>
      <RoundedBox args={[1.72, 1.1, 0.05]} radius={0.02}><meshStandardMaterial color="#111c27" roughness={0.4} /></RoundedBox>
      <mesh position={[0, 0, 0.03]}><planeGeometry args={[1.6, 1]} /><meshBasicMaterial map={tex} toneMapped={false} /></mesh>
      <mesh ref={line} position={[0, -0.32, 0.032]}><planeGeometry args={[0.02, 0.18]} /><meshBasicMaterial color={C.clay} toneMapped={false} /></mesh>
    </group>
  );
}

function Architecture({ quality }: { quality: RenderQuality }) {
  const wall = <meshStandardMaterial color={C.plaster} roughness={0.95} />;
  return (
    <group>
      {/* floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[3.5, 0, 0]} receiveShadow><planeGeometry args={[20, 12]} /><meshStandardMaterial color={C.floor} roughness={0.8} /></mesh>
      {/* back walls */}
      <mesh position={[0, 1.6, -3.2]} receiveShadow><boxGeometry args={[7, 3.2, 0.1]} />{wall}</mesh>
      <mesh position={[7.5, 1.6, -3.2]} receiveShadow><boxGeometry args={[8, 3.2, 0.1]} />{wall}</mesh>
      {/* navy feature wall behind reception */}
      <mesh position={[0, 1.6, -3.13]}><boxGeometry args={[3.4, 3.2, 0.04]} /><meshStandardMaterial color={C.navy} roughness={0.7} /></mesh>
      {/* dividing wall with doorway */}
      <mesh position={[3.6, 1.6, -2.1]}><boxGeometry args={[0.12, 3.2, 2.2]} />{wall}</mesh>
      <mesh position={[3.6, 2.75, 0.2]}><boxGeometry args={[0.12, 0.9, 2.4]} />{wall}</mesh>
      <mesh position={[3.6, 1.6, 2.6]}><boxGeometry args={[0.12, 3.2, 2.4]} />{wall}</mesh>
      {/* side walls */}
      <mesh position={[-3.5, 1.6, 0]}><boxGeometry args={[0.1, 3.2, 12]} />{wall}</mesh>
      <mesh position={[11.5, 1.6, 0]}><boxGeometry args={[0.1, 3.2, 12]} />{wall}</mesh>
      {/* ceiling light strips */}
      {[0, 7].map((x) => <mesh key={x} position={[x, 3.15, -0.5]} rotation={[Math.PI / 2, 0, 0]}><planeGeometry args={[2.4, 0.12]} /><meshBasicMaterial color="#eff8ff" toneMapped={false} /></mesh>)}

      {/* reception desk */}
      <group position={[0, 0, -1.2]}>
        <RoundedBox args={[2.6, 1.05, 0.62]} radius={0.06} position={[0, 0.525, 0]} castShadow receiveShadow><meshStandardMaterial color={C.linen} roughness={0.6} /></RoundedBox>
        <RoundedBox args={[2.75, 0.05, 0.75]} radius={0.02} position={[0, 1.07, 0.02]} castShadow><meshStandardMaterial color={C.oak} roughness={0.45} /></RoundedBox>
        <mesh position={[0, 0.5, 0.315]}><planeGeometry args={[2.3, 0.02]} /><meshStandardMaterial color={C.clay} /></mesh>
      </group>
      <Plant position={[-2.4, 0, -2.4]} scale={1.3} />
      <Plant position={[2.6, 0, -2.5]} />
      {/* waiting bench */}
      <RoundedBox args={[1.8, 0.42, 0.5]} radius={0.05} position={[-2.2, 0.21, 1.2]} rotation={[0, Math.PI / 2, 0]} receiveShadow castShadow><meshStandardMaterial color={C.navy2} roughness={0.85} /></RoundedBox>

      {/* consultation room */}
      <group position={[7, 0, 0]}>
        {/* window: bright panel that also lights the room */}
        <mesh position={[3.0, 1.7, -3.13]}><planeGeometry args={[2.2, 1.9]} /><meshBasicMaterial color="#d9efff" toneMapped={false} /></mesh>
        <mesh position={[3.0, 1.7, -3.12]}><planeGeometry args={[0.04, 1.9]} /><meshStandardMaterial color={C.oakDark} /></mesh>
        <WallDisplay position={[-1.9, 1.75, -3.1]} />
        {/* desk at the side */}
        <RoundedBox args={[1.5, 0.05, 0.75]} radius={0.02} position={[1.55, 0.76, -1.6]} castShadow receiveShadow><meshStandardMaterial color={C.oak} roughness={0.45} /></RoundedBox>
        {[[0.85, -1.9], [2.25, -1.9], [0.85, -1.3], [2.25, -1.3]].map(([x, z], i) => <mesh key={i} position={[x, 0.37, z]}><cylinderGeometry args={[0.02, 0.02, 0.74]} /><meshStandardMaterial color={C.oakDark} /></mesh>)}
        <mesh position={[1.4, 0.95, -1.75]} rotation={[-0.15, -0.3, 0]} castShadow><boxGeometry args={[0.5, 0.33, 0.02]} /><meshStandardMaterial color="#1a2633" roughness={0.3} /></mesh>
        <Chair position={[1.2, 0, -0.6]} rotation={Math.PI * 0.9} />
        <Chair position={[-1.4, 0, -0.2]} rotation={Math.PI * 0.15} />
        <Plant position={[-2.9, 0, -2.6]} scale={1.15} />
        {quality === 'high' && <mesh position={[0, 0.005, -1.0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow><circleGeometry args={[1.6, 48]} /><meshStandardMaterial color={C.floor} roughness={1} /></mesh>}
      </group>
    </group>
  );
}

function Lights({ quality }: { quality: RenderQuality }) {
  return (
    <>
      <hemisphereLight args={['#eaf5ff', '#314c68', 0.55]} />
      {/* cool key light from the window side */}
      <directionalLight position={[10, 4.5, 3]} intensity={2.1} color="#d9edff" castShadow={quality === 'high'}
        shadow-mapSize={[1024, 1024]} shadow-camera-left={-6} shadow-camera-right={6} shadow-camera-top={4} shadow-camera-bottom={-2} shadow-bias={-0.0004} shadow-normalBias={0.02} />
      <directionalLight position={[-3, 3, 4]} intensity={0.7} color="#cce9f5" />
      {/* rim lights behind the doctor positions (cool) */}
      <spotLight position={[0, 3, -3]} angle={0.6} penumbra={1} intensity={6} color="#cfe0ff" distance={6} />
      <spotLight position={[7, 3, -3]} angle={0.6} penumbra={1} intensity={6} color="#cfe0ff" distance={6} />
      {quality === 'high' && (
        <Environment resolution={128} frames={1}>
          <Lightformer form="rect" intensity={2.4} color="#e2f2ff" position={[5, 2, 2]} scale={[4, 3, 1]} />
          <Lightformer form="rect" intensity={0.8} color="#c9e8f4" position={[-5, 2, 2]} scale={[4, 3, 1]} />
          <Lightformer form="ring" intensity={1.2} color="#ffffff" position={[0, 5, 0]} scale={2} />
        </Environment>
      )}
    </>
  );
}

export default function ClinicScene({ avatar, phase, quality, reducedMotion, onArrive, onReady, className }: {
  avatar: AvatarId; phase: ClinicPhase; quality: RenderQuality; reducedMotion: boolean; onArrive?: () => void; onReady?: () => void; className?: string;
}) {
  const [doctorAt, setDoctorAt] = useState<'reception' | 'consultation'>(phase === 'consultation' ? 'consultation' : 'reception');
  useEffect(() => {
    if (phase === 'reception') setDoctorAt('reception');
    else if (phase === 'consultation' || reducedMotion) setDoctorAt('consultation');
    else {
      // swap while the camera is in the doorway (doctor out of frame)
      const t = setTimeout(() => setDoctorAt('consultation'), 1300);
      return () => clearTimeout(t);
    }
  }, [phase, reducedMotion]);

  return (
    <Canvas
      className={className}
      shadows={quality === 'high'}
      dpr={quality === 'high' ? [1, 1.75] : [1, 1]}
      gl={{ antialias: quality === 'high', powerPreference: 'high-performance', toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.02 }}
      camera={{ fov: 32, near: 0.05, far: 60, position: SHOTS.reception.pos.toArray() }}
      data-testid="clinic-canvas"
    >
      <color attach="background" args={['#e6eef6']} />
      <fog attach="fog" args={['#e6eef6', 9, 22]} />
      <Lights quality={quality} />
      <Architecture quality={quality} />
      <Suspense fallback={null}>
        <DoctorAvatar id={avatar} position={DOCTOR_SPOT[doctorAt]} onReady={onReady} />
      </Suspense>
      {quality === 'high' && <ContactShadows position={[DOCTOR_SPOT[doctorAt][0], 0.01, DOCTOR_SPOT[doctorAt][2]]} opacity={0.45} scale={3} blur={2.4} far={2} resolution={256} frames={Infinity} />}
      <CameraDirector phase={phase} reducedMotion={reducedMotion} onArrive={onArrive} />
    </Canvas>
  );
}
