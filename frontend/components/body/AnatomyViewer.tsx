'use client';

import { Component, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ErrorInfo, type ReactNode } from 'react';
import { Canvas, type ThreeEvent } from '@react-three/fiber';
import { OrbitControls, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { cx } from '@/components/ui';
import { regionLabel, REGIONS } from '@/lib/regions';
import type { Locale } from '@/lib/types';

const ATLAS_URL = '/body-map/bodyparts3d-atlas.glb';
const REGION_IDS = Object.keys(REGIONS);
const LAYER_IDS = ['all', 'muscles', 'skeleton', 'organs'] as const;
type LayerView = typeof LAYER_IDS[number];
const COPY = {
  en: {
    regions: 'Select body regions',
    layers: 'Anatomical layers',
    layerNames: { all: 'All', muscles: 'Muscles', skeleton: 'Skeleton', organs: 'Organs' },
    waiting: 'The model loads when this panel is near the screen.',
    loading: 'Loading anatomical model…',
    unavailable: 'The 3D atlas is unavailable. Select a region below; the 2D map is also available on the body-map page.',
  },
  fr: {
    regions: 'Sélectionner les zones du corps',
    layers: 'Couches anatomiques',
    layerNames: { all: 'Tout', muscles: 'Muscles', skeleton: 'Squelette', organs: 'Organes' },
    waiting: 'Le modèle se charge lorsque cette zone approche de l’écran.',
    loading: 'Chargement du modèle anatomique…',
    unavailable: "L’atlas 3D est indisponible. Sélectionnez une zone ci-dessous; la carte 2D reste accessible sur la page de carte corporelle.",
  },
  ar: {
    regions: 'اختر مناطق الجسم',
    layers: 'طبقات التشريح',
    layerNames: { all: 'الكل', muscles: 'العضلات', skeleton: 'الهيكل', organs: 'الأعضاء' },
    waiting: 'سيتم تحميل النموذج عند اقتراب هذه اللوحة من الشاشة.',
    loading: 'جارٍ تحميل النموذج التشريحي…',
    unavailable: 'المجسم ثلاثي الأبعاد غير متاح. اختر منطقة أدناه؛ وتتوفر الخريطة ثنائية الأبعاد في صفحة خريطة الجسم.',
  },
} satisfies Record<Locale, {
  regions: string;
  layers: string;
  layerNames: Record<LayerView, string>;
  waiting: string;
  loading: string;
  unavailable: string;
}>;

function regionAtPoint(point: THREE.Vector3): string {
  const { x, y, z } = point;
  const side = x >= 0 ? 'left' : 'right';
  if (y > 0.58) return 'head';
  if (Math.abs(x) > 0.21 && y > -0.45 && y < 0.48) return `${side}_arm`;
  if (y > 0.44) return 'neck';
  if (y > 0.34) return z < 0 ? 'back' : 'shoulders';
  if (y > 0.16) return z < 0 ? 'back' : 'chest';
  if (y > -0.02) return z < 0 ? 'back' : 'upper_abdomen';
  if (y > -0.16) return z < 0 ? 'back' : 'lower_abdomen';
  if (y > -0.27) return z < 0 ? 'back' : 'pelvis';
  if (Math.abs(x) > 0.07) return `${side}_leg`;
  return z < 0 ? 'back' : 'pelvis';
}

function AtlasModel({ value, onChange, onHover, onLoaded, layer }: {
  value: string[];
  onChange: (value: string[]) => void;
  onHover: (region: string | null) => void;
  onLoaded: () => void;
  layer: LayerView;
}) {
  const { scene } = useGLTF(ATLAS_URL);
  useEffect(() => onLoaded(), [onLoaded, scene]);
  const model = useMemo(() => {
    const clone = scene.clone(true);
    const translucentMaterials = new Map<THREE.Material, THREE.Material>();
    clone.traverse((object) => {
      if (!(object instanceof THREE.Mesh)) return;
      object.castShadow = false;
      object.receiveShadow = false;
      const opacity = object.userData.system === 'skin' ? 0.06 : object.userData.system === 'muscle' ? 0.36 : null;
      if (opacity === null) return;

      const soften = (material: THREE.Material) => {
        const existing = translucentMaterials.get(material);
        if (existing) return existing;
        const transparent = material.clone();
        transparent.transparent = true;
        transparent.opacity = opacity;
        transparent.depthWrite = false;
        transparent.side = THREE.DoubleSide;
        translucentMaterials.set(material, transparent);
        return transparent;
      };
      object.material = Array.isArray(object.material)
        ? object.material.map(soften)
        : soften(object.material);
    });
    return clone;
  }, [scene]);
  useEffect(() => {
    const visibleSystems = {
      all: new Set(['skin', 'muscle', 'bone', 'heart', 'lungs', 'liver', 'stomach', 'intestines']),
      muscles: new Set(['skin', 'muscle']),
      skeleton: new Set(['skin', 'bone']),
      organs: new Set(['skin', 'heart', 'lungs', 'liver', 'stomach', 'intestines']),
    } satisfies Record<LayerView, Set<string>>;
    model.traverse((object) => {
      if (object instanceof THREE.Mesh) object.visible = visibleSystems[layer].has(object.userData.system);
    });
  }, [layer, model]);

  const toggleAtPoint = (event: ThreeEvent<MouseEvent>) => {
    event.stopPropagation();
    const id = regionAtPoint(event.point);
    onChange(value.includes(id) ? value.filter((region) => region !== id) : [...value, id]);
  };
  const hoverAtPoint = (event: ThreeEvent<PointerEvent>) => onHover(regionAtPoint(event.point));

  return (
    <primitive
      object={model}
      onClick={toggleAtPoint}
      onPointerMove={hoverAtPoint}
      onPointerOut={() => onHover(null)}
    />
  );
}

function LayerPicker({ value, onChange, locale }: {
  value: LayerView;
  onChange: (value: LayerView) => void;
  locale: Locale;
}) {
  return (
    <div role="group" aria-label={COPY[locale].layers} className="absolute right-3 top-3 z-10 flex gap-1 rounded-full border border-brand-600/15 bg-white/85 p-1 shadow-soft backdrop-blur-md" data-testid="anatomy-layer-list">
      {LAYER_IDS.map((id) => (
        <button
          key={id}
          type="button"
          data-layer={id}
          aria-pressed={value === id}
          onClick={() => onChange(id)}
          className={cx(
            'rounded-full px-2 py-1 text-[10px] transition-colors',
            value === id ? 'bg-brand-600 text-white' : 'text-ink-600 hover:bg-brand-50',
          )}
        >
          {COPY[locale].layerNames[id]}
        </button>
      ))}
    </div>
  );
}

function RegionPicker({ value, onChange, locale }: {
  value: string[];
  onChange: (value: string[]) => void;
  locale: Locale;
}) {
  return (
    <div className="relative z-10 rounded-xl border border-brand-600/15 bg-white/90 p-2 shadow-soft backdrop-blur-md">
      <div role="group" aria-label={COPY[locale].regions} data-testid="anatomy-map-region-list" className="flex gap-1.5 overflow-x-auto pb-1">
        {REGION_IDS.map((id) => {
          const selected = value.includes(id);
          return (
            <button
              key={id}
              type="button"
              data-region={id}
              aria-pressed={selected}
              onClick={() => onChange(selected ? value.filter((region) => region !== id) : [...value, id])}
              className={cx(
                'shrink-0 rounded-full border px-2.5 py-1 text-[11px] transition-colors',
                selected ? 'border-brand-700 bg-brand-600 text-white' : 'border-ink-200 text-ink-600 hover:bg-brand-50',
              )}
            >
              {regionLabel(id, locale)}
            </button>
          );
        })}
      </div>
      <p className="mt-1 text-[10px] leading-4 text-ink-500" dir="ltr">
        <a
          href="https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html"
          target="_blank"
          rel="noreferrer"
          className="underline decoration-brand-600/30 underline-offset-2"
        >
          BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International
        </a>
      </p>
    </div>
  );
}

function Unavailable({ locale }: { locale: Locale }) {
  return (
    <div className="absolute inset-0 grid place-items-center bg-[#eaf4fa] p-4">
      <p role="alert" className="text-center text-sm text-ink-700">{COPY[locale].unavailable}</p>
    </div>
  );
}

class AtlasErrorBoundary extends Component<{ children: ReactNode; fallback: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, _info: ErrorInfo) {
    console.error('Unable to render the BodyParts3D atlas.', error);
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

export default function AnatomyViewer({ value, onChange, locale, className }: {
  value: string[];
  onChange: (value: string[]) => void;
  locale: Locale;
  className?: string;
}) {
  const [hover, setHover] = useState<string | null>(null);
  const [visible, setVisible] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [layer, setLayer] = useState<LayerView>('all');
  const containerRef = useRef<HTMLDivElement>(null);
  const unavailable = <Unavailable locale={locale} />;
  const markLoaded = useCallback(() => setLoaded(true), []);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    if (typeof IntersectionObserver === 'undefined') {
      setVisible(true);
      return;
    }

    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        setVisible(true);
        observer.disconnect();
      }
    }, { rootMargin: '160px' });
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={containerRef} className={cx('relative isolate h-full min-h-[280px] w-full overflow-hidden rounded-2xl bg-[#eaf4fa]', className)} data-testid="anatomy-map" data-atlas-loaded={loaded} data-atlas-layer={layer}>
      <AtlasErrorBoundary fallback={unavailable}>
        <Canvas
          className="!absolute !inset-0 !h-full !w-full"
          camera={{ position: [0, 0.12, 3.8], fov: 32, near: 0.1, far: 10 }}
          dpr={[1, 1.5]}
          data-testid="anatomy-canvas"
          fallback={unavailable}
        >
          <color attach="background" args={['#eaf4fa']} />
          <hemisphereLight args={['#f5fbff', '#a9c7d8', 1.2]} />
          <ambientLight intensity={0.6} />
          <directionalLight position={[2.5, 3, 3]} intensity={1.7} />
          <directionalLight position={[-2, 0.5, -2]} intensity={0.9} color="#8cecff" />
          {visible
            ? <Suspense fallback={null}>
              <AtlasModel value={value} onChange={onChange} onHover={setHover} onLoaded={markLoaded} layer={layer} />
            </Suspense>
            : null}
          <OrbitControls
            target={[0, 0, 0]}
            enablePan={false}
            minDistance={1.8}
            maxDistance={5}
            minPolarAngle={0.12}
            maxPolarAngle={Math.PI - 0.12}
          />
        </Canvas>
      </AtlasErrorBoundary>
      <div className="pointer-events-none absolute left-3 top-3 z-10 flex justify-center" aria-live="polite">
        {(hover || !visible || !loaded) && <span role="status" className="rounded-full border border-brand-600/15 bg-white/85 px-3 py-1 text-xs text-ink-700 shadow-soft backdrop-blur">
          {hover ? regionLabel(hover, locale) : visible ? COPY[locale].loading : COPY[locale].waiting}
        </span>}
      </div>
      <LayerPicker value={layer} onChange={setLayer} locale={locale} />
      <div className="absolute inset-x-3 bottom-3">
        <RegionPicker value={value} onChange={onChange} locale={locale} />
      </div>
    </div>
  );
}
