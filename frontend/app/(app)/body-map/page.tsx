'use client';
import dynamic from 'next/dynamic';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Box, Layers2, Stethoscope } from 'lucide-react';
import { post } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { useProfile, useSession } from '@/lib/store';
import { resolveQuality } from '@/lib/device';
import { regionLabel } from '@/lib/regions';
import type { Consultation } from '@/lib/types';
import { BodyMap2D } from '@/components/body/BodyMap2D';
import { Badge, Button, Card, ErrorBox, PageHeader, Tabs } from '@/components/ui';

const AnatomyViewer = dynamic(() => import('@/components/body/AnatomyViewer'), { ssr: false });

const COPY = {
  lead: ['Select where you feel symptoms. Rotate the 3D figure to reach the back. Your selection starts a consultation focused on these areas.', 'Sélectionnez où vous ressentez les symptômes. Faites pivoter la figure 3D pour atteindre le dos. Votre sélection lance une consultation ciblée.', 'حدد مكان الأعراض. أدر المجسم ثلاثي الأبعاد للوصول إلى الظهر. يبدأ اختيارك استشارة تركز على هذه المناطق.'],
  go: ['Discuss these areas with the assistant', "En parler avec l'assistante", 'ناقش هذه المناطق مع المساعد'],
  note: ['Educational orientation aid; not validated for diagnosis or treatment.', "Aide visuelle éducative; non validée pour le diagnostic ou le traitement.", 'وسيلة توجيه تعليمية؛ غير معتمدة للتشخيص أو العلاج.'],
};

export default function BodyMapPage() {
  const t = useT();
  const router = useRouter();
  const { locale, quality, me } = useSession();
  const L = locale === 'en' ? 0 : locale === 'fr' ? 1 : 2;
  const profile = useProfile();
  const [regions, setRegions] = useState<string[]>([]);
  const [view, setView] = useState<'3d' | '2d'>('2d');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  useEffect(() => { setView(resolveQuality(quality, me?.user.low_bandwidth ?? false) === 'off' ? '2d' : '3d'); }, [quality, me?.user.low_bandwidth]);

  const go = async () => {
    if (!profile) return;
    setBusy(true); setErr(null);
    try {
      const c = await post<Consultation>('/consultations', { profile_id: profile.id, persona_id: 'nour', language: locale, mode: 'text' });
      await post(`/consultations/${c.id}/turn`, { text: '', input_mode: 'bodymap', regions });
      router.push(`/consultation?id=${c.id}`);
    } catch (e) { setErr(e); setBusy(false); }
  };

  return (
    <>
      <PageHeader eyebrow={profile?.display_name} title={t('nav.bodymap')} lead={COPY.lead[L]}
        actions={<Tabs value={view} onChange={setView} items={[{ id: '3d', label: <span className="inline-flex items-center gap-1.5"><Box className="size-3.5" />3D</span> }, { id: '2d', label: <span className="inline-flex items-center gap-1.5"><Layers2 className="size-3.5" />2D</span> }]} />} />
      <div className="grid lg:grid-cols-[1.4fr_1fr] gap-6 items-start">
        <Card className="overflow-hidden">
          {view === '3d' ? <div className="h-[560px]"><AnatomyViewer value={regions} onChange={setRegions} locale={locale} className="!h-full" /></div> : <div className="p-6"><BodyMap2D value={regions} onChange={setRegions} /></div>}
          <p className="text-[12px] text-ink-400 px-5 py-3 border-t hairline">{COPY.note[L]}</p>
        </Card>
        <Card className="p-5 flex flex-col gap-4">
          <div className="eyebrow text-ink-400">{regions.length} ·</div>
          <div className="flex flex-wrap gap-1.5 min-h-10" data-testid="selected-regions">
            {regions.map((r) => <button key={r} onClick={() => setRegions(regions.filter((x) => x !== r))}><Badge tone="clay">{regionLabel(r, locale)} ×</Badge></button>)}
          </div>
          <ErrorBox error={err} />
          <Button variant="clay" size="lg" icon={<Stethoscope className="size-4" />} disabled={!regions.length} loading={busy} onClick={go} data-testid="bodymap-go">{COPY.go[L]}</Button>
        </Card>
      </div>
    </>
  );
}
