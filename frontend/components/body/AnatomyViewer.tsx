'use client';
/**
 * 3D anatomy viewer: a translucent "glass" mannequin with selectable regions and faint internal landmarks
 * (lungs, heart, stomach, spine) for orientation. Procedural geometry — orientation aid, not an anatomical atlas.
 */
import { useMemo, useState } from 'react';
import { Canvas, type ThreeEvent } from '@react-three/fiber';
import { Html, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import { regionLabel } from '@/lib/regions';
import type { Locale } from '@/lib/types';

type Part = { id: string; kind: 'capsule' | 'sphere' | 'box'; args: number[]; pos: [number, number, number]; rot?: [number, number, number] };

// metres, figure ~1.75 m, facing +Z. Patient's left = +X.
const PARTS: Part[] = [
  { id: 'head', kind: 'sphere', args: [0.11, 32, 24], pos: [0, 1.63, 0] },
  { id: 'neck', kind: 'capsule', args: [0.05, 0.06, 8, 16], pos: [0, 1.49, -0.01] },
  { id: 'throat', kind: 'sphere', args: [0.035, 16, 12], pos: [0, 1.47, 0.045] },
  { id: 'shoulders', kind: 'capsule', args: [0.06, 0.34, 8, 16], pos: [0, 1.41, -0.01], rot: [0, 0, Math.PI / 2] },
  { id: 'chest', kind: 'box', args: [0.34, 0.24, 0.2], pos: [0, 1.25, 0.01] },
  { id: 'upper_abdomen', kind: 'box', args: [0.3, 0.13, 0.19], pos: [0, 1.065, 0.015] },
  { id: 'lower_abdomen', kind: 'box', args: [0.29, 0.13, 0.19], pos: [0, 0.935, 0.015] },
  { id: 'pelvis', kind: 'box', args: [0.33, 0.12, 0.2], pos: [0, 0.81, 0] },
  { id: 'back', kind: 'box', args: [0.32, 0.5, 0.03], pos: [0, 1.12, -0.11] },
  { id: 'left_arm', kind: 'capsule', args: [0.045, 0.62, 8, 16], pos: [0.23, 1.06, 0], rot: [0, 0, 0.08] },
  { id: 'right_arm', kind: 'capsule', args: [0.045, 0.62, 8, 16], pos: [-0.23, 1.06, 0], rot: [0, 0, -0.08] },
  { id: 'left_leg', kind: 'capsule', args: [0.07, 0.68, 8, 16], pos: [0.09, 0.4, 0] },
  { id: 'right_leg', kind: 'capsule', args: [0.07, 0.68, 8, 16], pos: [-0.09, 0.4, 0] },
];

function Geo({ p }: { p: Part }) {
  if (p.kind === 'sphere') return <sphereGeometry args={p.args as [number, number, number]} />;
  if (p.kind === 'box') return <boxGeometry args={p.args as [number, number, number]} />;
  return <capsuleGeometry args={p.args as [number, number, number, number]} />;
}

function Region({ p, on, hover, setHover, toggle, label }: { p: Part; on: boolean; hover: boolean; setHover: (id: string | null) => void; toggle: (id: string) => void; label: string }) {
  const color = on ? '#c46a3d' : hover ? '#9fb1c4' : '#e9e1d3';
  return (
    <mesh position={p.pos} rotation={p.rot} userData={{ region: p.id }}
      onPointerOver={(e: ThreeEvent<PointerEvent>) => { e.stopPropagation(); setHover(p.id); document.body.style.cursor = 'pointer'; }}
      onPointerOut={() => { setHover(null); document.body.style.cursor = ''; }}
      onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); toggle(p.id); }}>
      <Geo p={p} />
      <meshPhysicalMaterial color={color} transparent opacity={on ? 0.85 : 0.38} roughness={0.15} metalness={0} clearcoat={1} clearcoatRoughness={0.2} depthWrite={false} side={THREE.DoubleSide} />
      {hover && <Html center distanceFactor={2.2} position={[0, 0, 0.16]} className="pointer-events-none"><div className="rounded-full bg-ink-900 text-bone-50 text-[12px] px-2.5 py-1 whitespace-nowrap">{label}</div></Html>}
    </mesh>
  );
}

function Internals() {
  const mat = useMemo(() => new THREE.MeshStandardMaterial({ color: '#b35a3a', transparent: true, opacity: 0.35, roughness: 0.6, depthWrite: false }), []);
  const bone = useMemo(() => new THREE.MeshStandardMaterial({ color: '#f6f1e8', transparent: true, opacity: 0.5, depthWrite: false }), []);
  return (
    <group raycast={() => null}>
      <mesh position={[-0.07, 1.27, 0]} scale={[0.07, 0.11, 0.07]} material={mat} raycast={() => null}><sphereGeometry args={[1, 16, 12]} /></mesh>
      <mesh position={[0.07, 1.27, 0]} scale={[0.07, 0.11, 0.07]} material={mat} raycast={() => null}><sphereGeometry args={[1, 16, 12]} /></mesh>
      <mesh position={[0.025, 1.22, 0.04]} scale={[0.04, 0.05, 0.035]} raycast={() => null}><sphereGeometry args={[1, 16, 12]} /><meshStandardMaterial color="#8f2f22" transparent opacity={0.6} depthWrite={false} /></mesh>
      <mesh position={[0.05, 1.06, 0.02]} scale={[0.07, 0.045, 0.05]} material={mat} raycast={() => null}><sphereGeometry args={[1, 16, 12]} /></mesh>
      {Array.from({ length: 16 }, (_, i) => <mesh key={i} position={[0, 0.86 + i * 0.04, -0.07]} material={bone} raycast={() => null}><boxGeometry args={[0.03, 0.025, 0.03]} /></mesh>)}
    </group>
  );
}

export default function AnatomyViewer({ value, onChange, locale, className }: { value: string[]; onChange: (v: string[]) => void; locale: Locale; className?: string }) {
  const [hover, setHover] = useState<string | null>(null);
  const toggle = (id: string) => onChange(value.includes(id) ? value.filter((x) => x !== id) : [...value, id]);
  return (
    <Canvas className={className} camera={{ position: [0, 1.15, 2.6], fov: 35 }} dpr={[1, 1.75]} data-testid="anatomy-canvas">
      <color attach="background" args={['#0b1b2b']} />
      <hemisphereLight args={['#fff4e6', '#13283d', 1.1]} />
      <directionalLight position={[2, 3, 3]} intensity={1.6} />
      <directionalLight position={[-2, 1, -2]} intensity={0.8} color="#9fb1c4" />
      <group>
        {PARTS.map((p) => <Region key={p.id} p={p} on={value.includes(p.id)} hover={hover === p.id} setHover={setHover} toggle={toggle} label={regionLabel(p.id, locale)} />)}
        <Internals />
      </group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]}><circleGeometry args={[0.6, 48]} /><meshBasicMaterial color="#13283d" /></mesh>
      <OrbitControls target={[0, 1.0, 0]} enablePan={false} minDistance={1.4} maxDistance={4} minPolarAngle={0.5} maxPolarAngle={1.9} />
    </Canvas>
  );
}
