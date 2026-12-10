'use client';
import { forwardRef, useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import {
  Activity, AlertTriangle, Bell, Boxes, CalendarClock, FileStack, FlaskConical,
  FolderOpen, Loader2, MessageCircle, Pill, Search, UsersRound, X,
  type LucideIcon,
} from 'lucide-react';
import { useT } from '@/lib/i18n';
import type { TriageLevel } from '@/lib/types';

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ');

type BtnVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'clay' | 'light';
const BTN: Record<BtnVariant, string> = {
  primary: 'bg-brand-600 text-white hover:bg-brand-700 shadow-soft',
  clay: 'bg-cyan-600 text-white hover:bg-cyan-500 shadow-soft',
  secondary: 'bg-bone-50 text-ink-900 border hairline hover:bg-bone-200',
  ghost: 'text-ink-700 hover:bg-brand-600/5',
  danger: 'bg-emergency text-white hover:brightness-110',
  light: 'bg-bone-50/10 text-bone-50 border border-bone-50/20 hover:bg-bone-50/20',
};

export const Button = forwardRef<HTMLButtonElement, ButtonHTMLAttributes<HTMLButtonElement> & { variant?: BtnVariant; size?: 'sm' | 'md' | 'lg'; loading?: boolean; icon?: ReactNode }>(
  function Button({ variant = 'primary', size = 'md', loading, icon, className, children, disabled, ...rest }, ref) {
    const sz = size === 'sm' ? 'h-8 px-3 text-[13px] gap-1.5' : size === 'lg' ? 'h-12 px-6 text-[15px] gap-2.5' : 'h-10 px-4 text-sm gap-2';
    return (
      <button ref={ref} disabled={disabled || loading} className={cx('inline-flex items-center justify-center rounded-full font-medium transition-[background,transform,box-shadow] active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none whitespace-nowrap', sz, BTN[variant], className)} {...rest}>
        {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
        {children}
      </button>
    );
  },
);

export function Card({ className, children, as: As = 'section', ...rest }: { className?: string; children: ReactNode; as?: 'section' | 'div' | 'article' } & Record<string, unknown>) {
  return <As className={cx('rounded-2xl bg-bone-50 border hairline shadow-soft', className)} {...rest}>{children}</As>;
}

export function CardHeader({ eyebrow, title, action, className }: { eyebrow?: ReactNode; title: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cx('flex items-start justify-between gap-4 px-5 pt-5 pb-3', className)}>
      <div className="min-w-0">
        {eyebrow && <div className="eyebrow text-ink-400 mb-1">{eyebrow}</div>}
        <h2 className="font-display text-[1.35rem] leading-tight text-ink-900">{title}</h2>
      </div>
      {action}
    </div>
  );
}

export function PageHeader({ eyebrow, title, lead, actions }: { eyebrow?: string; title: ReactNode; lead?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4 mb-8 animate-rise">
      <div className="max-w-2xl">
        {eyebrow && <div className="eyebrow text-cyan-600 mb-2">{eyebrow}</div>}
        <h1 className="font-display text-[2.1rem] md:text-[2.6rem] leading-[1.05] tracking-[-0.01em] text-ink-900">{title}</h1>
        {lead && <p className="mt-3 text-ink-600 text-[15px] leading-relaxed">{lead}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

const TRI: Record<TriageLevel, string> = {
  routine: 'bg-routine-bg text-routine', soon: 'bg-soon-bg text-soon', urgent: 'bg-urgent-bg text-urgent', emergency: 'bg-emergency text-white',
};
export function TriageBadge({ level, className }: { level: TriageLevel | null | undefined; className?: string }) {
  const t = useT();
  if (!level) return null;
  return (
    <span className={cx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[12px] font-medium', TRI[level], className)} data-level={level}>
      <span className={cx('size-1.5 rounded-full', level === 'emergency' ? 'bg-white' : 'bg-current')} aria-hidden />
      {t(`tri.${level}`)}
    </span>
  );
}

const PROV: Record<string, string> = {
  patient_reported: 'border-ink-300 text-ink-700', extracted: 'border-sand-400 text-umber-600', model_hypothesis: 'border-clay-400 text-clay-700 border-dashed',
  unknown: 'border-ink-200 text-ink-400', clinician_validated: 'border-routine text-routine',
};
export function ProvenanceTag({ kind, label }: { kind: string; label: string }) {
  return <span title={kind} className={cx('inline-block rounded border px-1.5 py-px text-[10.5px] leading-4 eyebrow !tracking-[0.06em]', PROV[kind] || PROV.unknown)}>{label}</span>;
}

export function Badge({ children, tone = 'neutral', className }: { children: ReactNode; tone?: 'neutral' | 'clay' | 'ink' | 'ok' | 'warn' | 'bad'; className?: string }) {
  const tones = { neutral: 'bg-ink-900/5 text-ink-700', clay: 'bg-clay-300/40 text-clay-700', ink: 'bg-ink-900 text-bone-50', ok: 'bg-routine-bg text-routine', warn: 'bg-soon-bg text-soon', bad: 'bg-emergency-bg text-emergency' };
  return <span className={cx('inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[12px] font-medium', tones[tone], className)}>{children}</span>;
}

export function Field({ label, hint, error, children, className }: { label: ReactNode; hint?: ReactNode; error?: ReactNode; children: (id: string) => ReactNode; className?: string }) {
  const id = useId();
  return (
    <div className={cx('flex flex-col gap-1.5', className)}>
      <label htmlFor={id} className="text-[13px] font-medium text-ink-700">{label}</label>
      {children(id)}
      {hint && !error && <p className="text-[12px] text-ink-400">{hint}</p>}
      {error && <p className="text-[12px] text-emergency" role="alert">{error}</p>}
    </div>
  );
}

const inputCls = 'w-full rounded-xl border hairline bg-bone-50 px-3.5 h-11 text-[15px] text-ink-900 placeholder:text-ink-400 outline-none focus:border-cyan-600 focus:ring-4 focus:ring-cyan-200/70 transition';
export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...p }, ref) {
  return <input ref={ref} className={cx(inputCls, className)} {...p} />;
});
export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...p }, ref) {
  return <textarea ref={ref} className={cx(inputCls, 'h-auto py-2.5 min-h-24 resize-y', className)} {...p} />;
});
export function Select({ className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cx(inputCls, 'pe-8 appearance-none bg-[url("data:image/svg+xml;utf8,<svg xmlns=%27http://www.w3.org/2000/svg%27 width=%2712%27 height=%2712%27 viewBox=%270 0 12 12%27><path d=%27M2 4l4 4 4-4%27 fill=%27none%27 stroke=%27%230b1b2b%27 stroke-width=%271.4%27/></svg>")] bg-no-repeat bg-[position:right_12px_center] rtl:bg-[position:left_12px_center]', className)} {...p}>{children}</select>;
}

export function Checkbox({ checked, onChange, children, id }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode; id?: string }) {
  const auto = useId();
  const cid = id || auto;
  return (
    <label htmlFor={cid} className="flex items-start gap-3 cursor-pointer select-none group">
      <input id={cid} type="checkbox" className="peer sr-only" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span aria-hidden className="mt-0.5 grid place-items-center size-5 shrink-0 rounded-md border border-ink-300 bg-bone-50 peer-checked:bg-brand-600 peer-checked:border-brand-600 peer-focus-visible:ring-4 peer-focus-visible:ring-cyan-200/70 transition">
        <svg viewBox="0 0 12 12" className={cx('size-3 text-bone-50', checked ? 'opacity-100' : 'opacity-0')}><path d="M2.5 6.2 5 8.6l4.5-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
      </span>
      <span className="text-[14px] leading-relaxed text-ink-700">{children}</span>
    </label>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className="flex items-center justify-between gap-4 w-full py-2 text-start">
      <span className="text-[14px] text-ink-700">{label}</span>
      <span className={cx('relative h-6 w-11 rounded-full transition shrink-0', checked ? 'bg-brand-600' : 'bg-ink-200')}>
        <span className={cx('absolute top-0.5 size-5 rounded-full bg-white shadow transition-all', checked ? 'start-[22px]' : 'start-0.5')} />
      </span>
    </button>
  );
}

export function Spinner({ label }: { label?: string }) {
  const t = useT();
  return (
    <div className="flex items-center gap-2 text-ink-400 text-sm py-8 justify-center" role="status">
      <Loader2 className="size-4 animate-spin" aria-hidden /> {label ?? t('c.loading')}
    </div>
  );
}

type EmptyScene = 'default' | 'appointments' | 'reports' | 'labs' | 'prescriptions' | 'patients' | 'inventory' | 'notifications' | 'search' | 'documents' | 'messages' | 'organizations';
const EMPTY_SCENE_ICONS: Record<EmptyScene, LucideIcon> = {
  default: Activity,
  appointments: CalendarClock,
  reports: FileStack,
  labs: FlaskConical,
  prescriptions: Pill,
  patients: UsersRound,
  inventory: Boxes,
  notifications: Bell,
  search: Search,
  documents: FolderOpen,
  messages: MessageCircle,
  organizations: UsersRound,
};

export function Empty({
  children,
  action,
  icon,
  scene = 'default',
  className,
}: {
  children: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
  scene?: EmptyScene;
  className?: string;
}) {
  const Illustration = EMPTY_SCENE_ICONS[scene];
  return (
    <div className={cx('flex flex-col items-center text-center gap-3 py-10 px-6 text-ink-400', className)}>
      <div aria-hidden="true" className="relative grid size-14 place-items-center rounded-2xl bg-brand-50 text-brand-700 ring-1 ring-brand-600/10">
        {icon ?? <Illustration className="size-6" strokeWidth={1.6} />}
        <span className="absolute -end-1 -top-1 size-3 rounded-full border-2 border-white bg-cyan-500" />
      </div>
      <p className="text-[14px] max-w-sm">{children}</p>
      {action}
    </div>
  );
}

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const t = useT();
  if (!error) return null;
  const code = (error as { code?: string })?.code;
  return (
    <div role="alert" className="flex items-center gap-3 rounded-xl border border-emergency/30 bg-emergency-bg/60 px-4 py-3 text-[14px] text-emergency">
      <AlertTriangle className="size-4 shrink-0" aria-hidden />
      <span className="flex-1">{t('c.error')} {code && <code className="text-[12px] opacity-70">({code})</code>}</span>
      {onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>{t('c.retry')}</Button>}
    </div>
  );
}

export function Modal({ open, onClose, title, children, wide, dismissable = true }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; wide?: boolean; dismissable?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const t = useT();
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => { e.preventDefault(); if (dismissable) onClose(); }}
      onClick={(e) => { if (dismissable && e.target === ref.current) onClose(); }}
      className={cx('m-auto rounded-2xl bg-bone-50 p-0 shadow-lift backdrop:bg-ink-950/50 backdrop:backdrop-blur-sm w-[calc(100%-2rem)]', wide ? 'max-w-3xl' : 'max-w-lg')}
    >
      {open && (
        <div className="p-6">
          <div className="flex items-start justify-between gap-4 mb-4">
            <h2 className="font-display text-2xl text-ink-900">{title}</h2>
            {dismissable && <button onClick={onClose} className="p-1.5 rounded-full hover:bg-ink-900/5 text-ink-500" aria-label={t('c.close')}><X className="size-5" /></button>}
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}

export function Stat({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: 'default' | 'alert' }) {
  return (
    <div className="rounded-2xl border hairline bg-bone-50 px-5 py-4">
      <div className="eyebrow text-ink-400">{label}</div>
      <div className={cx('font-display text-4xl mt-1 tabular', tone === 'alert' ? 'text-urgent' : 'text-ink-900')}>{value}</div>
      {sub && <div className="text-[12px] text-ink-400 mt-1">{sub}</div>}
    </div>
  );
}

export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { id: T; label: ReactNode }[] }) {
  return (
    <div role="tablist" className="inline-flex rounded-full bg-ink-900/5 p-1 gap-1">
      {items.map((it) => (
        <button key={it.id} type="button" role="tab" aria-selected={value === it.id} onClick={() => onChange(it.id)}
          className={cx('px-3.5 h-8 rounded-full text-[13px] font-medium transition', value === it.id ? 'bg-bone-50 text-brand-700 shadow-soft' : 'text-ink-500 hover:text-ink-800')}>
          {it.label}
        </button>
      ))}
    </div>
  );
}

/** Destructive action behind an explicit in-app confirmation (no native confirm()). */
export function ConfirmButton({ onConfirm, children, message, confirmLabel, icon, variant = 'ghost', size = 'md', className, testId }: {
  onConfirm: () => Promise<unknown> | void; children: ReactNode; message?: ReactNode; confirmLabel?: string; icon?: ReactNode;
  variant?: BtnVariant; size?: 'sm' | 'md' | 'lg'; className?: string; testId?: string;
}) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  return (
    <>
      <Button variant={variant} size={size} icon={icon} className={className} onClick={() => setOpen(true)} data-testid={testId}>{children}</Button>
      <Modal open={open} onClose={() => setOpen(false)} title={children}>
        <p className="text-[14.5px] text-ink-600">{message ?? t('c.confirm_delete')}</p>
        <div className="flex justify-end gap-2 mt-6">
          <Button variant="ghost" onClick={() => setOpen(false)}>{t('c.cancel')}</Button>
          <Button variant="danger" loading={busy} data-testid={testId ? `${testId}-confirm` : undefined}
            onClick={async () => { setBusy(true); try { await onConfirm(); setOpen(false); } finally { setBusy(false); } }}>{confirmLabel ?? t('c.delete')}</Button>
        </div>
      </Modal>
    </>
  );
}
