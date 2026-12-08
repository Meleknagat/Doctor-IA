'use client';
import { Check, Minus } from 'lucide-react';
import { post } from '@/lib/api';
import { useT } from '@/lib/i18n';
import type { Medication } from '@/lib/types';
import { cx } from '@/components/ui';

export const todayKey = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

/** Dose checklist for today: one row per reminder time, logged as taken / skipped. */
export function MedsToday({ meds, onChange }: { meds: Medication[]; onChange: () => void }) {
  const t = useT();
  const day = todayKey();
  const rows = meds.filter((m) => m.active).flatMap((m) => m.reminder_times.map((time) => ({ m, time, slot: `${day}T${time}`, log: m.logs.find((l) => l.scheduled_for === `${day}T${time}`) })))
    .sort((a, b) => a.time.localeCompare(b.time));
  if (!rows.length) return <p className="text-[14px] text-ink-400 px-5 pb-5">{t('c.none')}</p>;
  const log = async (mid: string, slot: string, status: 'taken' | 'skipped') => {
    await post(`/medications/${mid}/log`, { scheduled_for: slot, status });
    onChange();
  };
  return (
    <ul className="divide-y divide-ink-900/8">
      {rows.map(({ m, time, slot, log: l }) => (
        <li key={slot + m.id} className="flex items-center gap-3 px-5 py-3">
          <span className="font-mono text-[13px] text-ink-400 w-12 tabular">{time}</span>
          <div className="flex-1 min-w-0">
            <div className="text-[14.5px] text-ink-900 truncate">{m.name} {m.strength && <span className="text-ink-400">· {m.strength}</span>}</div>
            {m.instructions && <div className="text-[12px] text-ink-400 truncate">{m.instructions}</div>}
          </div>
          <div className="flex gap-1.5">
            <button onClick={() => log(m.id, slot, 'taken')} aria-pressed={l?.status === 'taken'} aria-label={`${t('med.taken')} ${m.name} ${time}`}
              className={cx('size-8 rounded-full grid place-items-center border transition', l?.status === 'taken' ? 'bg-routine text-white border-routine' : 'hairline text-ink-400 hover:text-routine hover:border-routine')}>
              <Check className="size-4" />
            </button>
            <button onClick={() => log(m.id, slot, 'skipped')} aria-pressed={l?.status === 'skipped'} aria-label={`${t('med.skipped')} ${m.name} ${time}`}
              className={cx('size-8 rounded-full grid place-items-center border transition', l?.status === 'skipped' ? 'bg-ink-600 text-white border-ink-600' : 'hairline text-ink-400 hover:text-ink-700')}>
              <Minus className="size-4" />
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}
