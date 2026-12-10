'use client';
/** Accessible 2D body map (front/back). Every region is a real button (keyboard + screen reader). */
import { useState } from 'react';
import { RotateCcw } from 'lucide-react';
import { regionLabel } from '@/lib/regions';
import { useSession } from '@/lib/store';
import { cx } from '@/components/ui';

type Shape = { id: string; d?: string; e?: [number, number, number, number]; view: 'front' | 'back' | 'both' };

// viewBox 0 0 200 440. Patient's left appears on the viewer's right in the front view.
const SHAPES: Shape[] = [
  { id: 'head', e: [100, 36, 23, 28], view: 'both' },
  { id: 'face', e: [100, 44, 14, 15], view: 'front' },
  { id: 'eyes', d: 'M88 35h24v7H88z', view: 'front' },
  { id: 'ears', d: 'M74 34h6v14h-6zM120 34h6v14h-6z', view: 'front' },
  { id: 'throat', d: 'M91 64h18v15H91z', view: 'front' },
  { id: 'neck', d: 'M89 62h22v18H89z', view: 'back' },
  { id: 'shoulders', d: 'M58 84q8-8 26-6l-2 16H62zM142 84q-8-8-26-6l2 16h20z', view: 'both' },
  { id: 'chest', d: 'M70 92h60l-2 44H72z', view: 'front' },
  { id: 'upper_abdomen', d: 'M72 136h56l-2 32H74z', view: 'front' },
  { id: 'lower_abdomen', d: 'M74 168h52l-1 28H75z', view: 'front' },
  { id: 'pelvis', d: 'M75 196h50l4 26H71z', view: 'both' },
  { id: 'back', d: 'M70 92h60l-4 104H74z', view: 'back' },
  { id: 'right_arm', d: 'M56 96l14 2-8 70-6 62-12-1 2-64z', view: 'front' },
  { id: 'left_arm', d: 'M144 96l-14 2 8 70 6 62 12-1-2-64z', view: 'front' },
  { id: 'left_arm', d: 'M56 96l14 2-8 70-6 62-12-1 2-64z', view: 'back' },
  { id: 'right_arm', d: 'M144 96l-14 2 8 70 6 62 12-1-2-64z', view: 'back' },
  { id: 'right_leg', d: 'M72 222h26l-3 106-4 92H79l-3-92z', view: 'front' },
  { id: 'left_leg', d: 'M128 222h-26l3 106 4 92h12l3-92z', view: 'front' },
  { id: 'left_leg', d: 'M72 222h26l-3 106-4 92H79l-3-92z', view: 'back' },
  { id: 'right_leg', d: 'M128 222h-26l3 106 4 92h12l3-92z', view: 'back' },
];

export function BodyMap2D({ value, onChange, className }: { value: string[]; onChange: (v: string[]) => void; className?: string }) {
  const locale = useSession((s) => s.locale);
  const [view, setView] = useState<'front' | 'back'>('front');
  const [hover, setHover] = useState<string | null>(null);
  const toggle = (id: string) => onChange(value.includes(id) ? value.filter((x) => x !== id) : [...value, id]);
  const shapes = SHAPES.filter((s) => s.view === 'both' || s.view === view);
  const labelFront = locale === 'ar' ? 'أمام' : locale === 'en' ? 'Front' : 'Face';
  const labelBack = locale === 'ar' ? 'خلف' : locale === 'en' ? 'Back' : 'Dos';

  return (
    <div className={cx('flex flex-col items-center gap-3', className)} data-testid="bodymap-2d">
      <div className="flex items-center gap-2">
        <button type="button" onClick={() => setView(view === 'front' ? 'back' : 'front')} className="inline-flex items-center gap-1.5 h-8 px-3 rounded-full border hairline text-[13px] text-ink-700 hover:bg-ink-900/5">
          <RotateCcw className="size-3.5" /> {view === 'front' ? labelBack : labelFront}
        </button>
        <span className="eyebrow text-ink-400">{view === 'front' ? labelFront : labelBack}</span>
      </div>
      <svg viewBox="0 0 200 440" className="h-[380px] w-auto" role="group" aria-label="Body map">
        {/* silhouette outline for context */}
        <g fill="none" stroke="#a8d1b3" strokeOpacity="0.28" strokeWidth="1">
          <ellipse cx="100" cy="36" rx="23" ry="28" />
          <path d="M89 62v18M111 62v18M62 84q-8 4-6 12l-12 132M138 84q8 4 6 12l12 132M70 92l2 104-1 26M130 92l-2 104 1 26M79 420l-3-92-4-106M121 420l3-92 4-106M98 222l-3 106-4 92M102 222l3 106 4 92" />
        </g>
        {shapes.map((s, i) => {
          const on = value.includes(s.id);
          const hl = hover === s.id;
          const common = {
            role: 'button', tabIndex: 0, 'aria-pressed': on, 'aria-label': regionLabel(s.id, locale), 'data-region': s.id,
            onClick: () => toggle(s.id), onKeyDown: (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(s.id); } },
            onMouseEnter: () => setHover(s.id), onMouseLeave: () => setHover(null), onFocus: () => setHover(s.id), onBlur: () => setHover(null),
            className: 'cursor-pointer outline-none transition-[fill,fill-opacity]',
            fill: on ? '#45e99b' : '#267047', fillOpacity: on ? 0.78 : hl ? 0.32 : 0.18, stroke: on ? '#aaf4c4' : '#7cb68c', strokeOpacity: on ? 0.95 : hl ? 0.7 : 0.48, strokeWidth: 1,
          };
          return s.e ? <ellipse key={i} cx={s.e[0]} cy={s.e[1]} rx={s.e[2]} ry={s.e[3]} {...common} /> : <path key={i} d={s.d} {...common} />;
        })}
      </svg>
      <div className="min-h-6 text-[13px] text-ink-600 text-center">{hover ? regionLabel(hover, locale) : ' '}</div>
      <button type="button" aria-pressed={value.includes('skin')} onClick={() => toggle('skin')} className={cx('h-8 px-3 rounded-full border text-[13px]', value.includes('skin') ? 'bg-clay-500 text-white border-clay-500' : 'hairline text-ink-600 hover:bg-ink-900/5')}>
        {regionLabel('skin', locale)}
      </button>
    </div>
  );
}
