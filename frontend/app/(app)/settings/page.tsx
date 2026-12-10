'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Download, Plus, Trash2, UserRound } from 'lucide-react';
import { ApiError, del, download, get, patch, post } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { LOCALES, useT } from '@/lib/i18n';
import { useSession, type Quality } from '@/lib/store';
import { splitList } from '@/lib/format';
import type { Profile, SystemStatus } from '@/lib/types';
import { refreshMe } from '@/components/shell/Providers';
import { Badge, Button, Card, CardHeader, Checkbox, ConfirmButton, ErrorBox, Field, Input, Modal, PageHeader, Select, Toggle } from '@/components/ui';

export default function SettingsPage() {
  const t = useT();
  const router = useRouter();
  const { me, setLocale, quality, setQuality, setMe } = useSession();
  const status = useApi<SystemStatus>('/system/status');
  const [name, setName] = useState(me?.user.display_name ?? '');
  const [saved, setSaved] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [profileOpen, setProfileOpen] = useState<Profile | 'new' | null>(null);
  const [delOpen, setDelOpen] = useState(false);
  const [delText, setDelText] = useState('');
  useEffect(() => { if (me) setName(me.user.display_name); }, [me]);
  if (!me) return null;
  const u = me.user;

  const save = async (body: Record<string, unknown>) => {
    setErr(null);
    try { await patch('/me', body); await refreshMe(); setSaved(true); setTimeout(() => setSaved(false), 1800); } catch (e) { setErr(e); }
  };
  const consent = async (scope: string, granted: boolean) => { await post('/me/consents', { scope, granted }); await refreshMe(); };
  const exportData = async () => {
    const data = await get('/me/export');
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a');
    a.href = url; a.download = `medverse-export-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  };
  const exportFhirData = async () => {
    setErr(null);
    try { await download('/me/export/fhir', 'medverse-fhir-r4.json'); }
    catch (e) { setErr(e); }
  };
  const deleteAccount = async () => {
    await post('/me/delete', { confirm: 'DELETE' });
    setMe(null);
    router.replace('/');
  };

  return (
    <div className="max-w-4xl">
      <PageHeader title={t('s.title')} />
      {saved && <p role="status" className="mb-4 text-[13px] text-routine">{t('s.saved')}</p>}
      <ErrorBox error={err} />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader title={t('s.account')} eyebrow={u.email} />
          <div className="px-5 pb-5 grid sm:grid-cols-3 gap-4 items-end">
            <Field label={t('a.name')}>{(id) => <Input id={id} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} onBlur={() => name.trim() && name !== u.display_name && save({ display_name: name.trim() })} data-testid="settings-name" />}</Field>
            <Field label={t('a.language')}>{(id) => (
              <Select id={id} value={u.locale} onChange={(e) => { const l = e.target.value as typeof u.locale; setLocale(l); void save({ locale: l }); }} data-testid="settings-locale">
                {LOCALES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
              </Select>
            )}</Field>
            <Field label={t('a.region')}>{(id) => (
              <Select id={id} value={u.region} onChange={(e) => save({ region: e.target.value })}>
                <option value="TN">Tunisie / Tunisia</option><option value="FR">France</option><option value="DEFAULT">Other (112)</option>
              </Select>
            )}</Field>
          </div>
        </Card>

        {u.role === 'patient' && (
          <Card>
            <CardHeader title={t('s.family')} action={<Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setProfileOpen('new')} data-testid="profile-add">{t('s.add_profile')}</Button>} />
            <ul className="divide-y divide-ink-900/8">
              {me.profiles.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center gap-3 px-5 py-3">
                  <UserRound className="size-4 text-ink-400" />
                  <div className="flex-1 min-w-40">
                    <div className="text-[14.5px] text-ink-900">{p.display_name} <span className="text-ink-400 text-[12.5px]">· {p.relationship}{p.age != null ? ` · ${p.age}` : ''}</span></div>
                    <div className="text-[12px] text-ink-400">{[...p.allergies.map((a) => `${t("s.allergies")}: ${a}`), ...p.conditions].join(' · ') || '—'}</div>
                  </div>
                  {p.is_minor && <Badge tone="clay">minor{p.guardian_attested ? " · guardian attested" : ""}</Badge>}
                  <Button size="sm" variant="secondary" onClick={() => setProfileOpen(p)}>{t('c.edit')}</Button>
                  {p.relationship !== 'self' && <ConfirmButton size="sm" icon={<Trash2 className="size-3.5" />} onConfirm={async () => { await del(`/profiles/${p.id}`); await refreshMe(); }}>{t('c.delete')}</ConfirmButton>}
                </li>
              ))}
            </ul>
          </Card>
        )}

        <Card>
          <CardHeader title={t('s.accessibility')} />
          <div className="px-5 pb-4 divide-y divide-ink-900/8">
            <Toggle checked={u.low_bandwidth} onChange={(v) => save({ low_bandwidth: v })} label={t('s.lowbw')} />
            <Toggle checked={u.reduced_motion} onChange={(v) => save({ reduced_motion: v })} label={t('s.motion')} />
            <label className="flex items-center justify-between py-2 text-[14px] text-ink-700">{t('k.quality')}
              <select value={quality} onChange={(e) => setQuality(e.target.value as Quality)} className="h-9 rounded-full border hairline bg-bone-50 px-3 text-[13px]" data-testid="settings-quality">
                {(['auto', 'high', 'low', 'off'] as const).map((q) => <option key={q} value={q}>{t(`k.q.${q}`)}</option>)}
              </select>
            </label>
          </div>
        </Card>

        <Card>
          <CardHeader title={t('s.privacy')} eyebrow={`consent ${me.consent_version}`} />
          <div className="px-5 pb-5 flex flex-col gap-4">
            {(['voice', 'browser_stt', 'sharing'] as const).map((scope) => (
              <Checkbox key={scope} checked={!!me.consents[scope]?.granted} onChange={(v) => consent(scope, v)} id={`consent-${scope}`}>{t(`o.${scope}`)}</Checkbox>
            ))}
            <p className="text-[13px] text-ink-500">{t('o.data')}</p>
            {u.role === 'patient' && <p className="text-[12px] text-ink-400">{t('s.fhir_note')}</p>}
            <div className="flex flex-wrap gap-2 pt-2 border-t hairline">
              <Button variant="secondary" icon={<Download className="size-4" />} onClick={exportData} data-testid="export-data">{t('s.export')}</Button>
              {u.role === 'patient' && <Button variant="secondary" icon={<Download className="size-4" />} onClick={exportFhirData} data-testid="export-fhir">{t('s.export.fhir')}</Button>}
              <Button variant="ghost" className="text-emergency" icon={<Trash2 className="size-4" />} onClick={() => setDelOpen(true)} data-testid="delete-account">{t('s.delete')}</Button>
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader title={t('s.system')} />
          {status.data && (
            <dl className="px-5 pb-5 grid sm:grid-cols-2 gap-x-6 gap-y-2 text-[13.5px]" data-testid="system-status">
              <Row k="Data mode" v={status.data.data_mode} />
              <Row k="LLM" v={`${status.data.llm.provider}${status.data.llm.model ? ` · ${status.data.llm.model}` : ''} · ${status.data.llm.available ? 'available' : 'off'}`} />
              <Row k="Speech-to-text" v={`${status.data.stt.provider} · ${status.data.stt.available ? 'available' : 'off'}`} />
              <Row k="Text-to-speech" v={`${status.data.tts.provider} · ${status.data.tts.available ? 'available' : 'browser voice fallback'}`} />
              <Row k="Knowledge" v={`${status.data.knowledge.sources} sources · ${status.data.knowledge.chunks} chunks · ${status.data.embeddings}`} />
              <Row k="Safety rules" v={`${status.data.safety.rules} · ${status.data.safety.protocol_version}${status.data.safety.clinically_reviewed ? '' : ' (draft)'}`} />
            </dl>
          )}
        </Card>
      </div>

      {profileOpen && <ProfileModal profile={profileOpen === 'new' ? null : profileOpen} onClose={() => setProfileOpen(null)} />}
      <Modal open={delOpen} onClose={() => setDelOpen(false)} title={t('s.delete')}>
        <p className="text-[14px] text-ink-600 mb-4">{t('s.delete.d')}</p>
        <Input value={delText} onChange={(e) => setDelText(e.target.value)} aria-label="DELETE" data-testid="delete-confirm-text" />
        <div className="flex justify-end gap-2 mt-5"><Button variant="ghost" onClick={() => setDelOpen(false)}>{t('c.cancel')}</Button><Button variant="danger" disabled={delText !== 'DELETE'} onClick={deleteAccount}>{t('s.delete')}</Button></div>
      </Modal>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return <div className="flex justify-between gap-4 border-b hairline py-1.5"><dt className="text-ink-500">{k}</dt><dd className="text-ink-900 text-end">{v}</dd></div>;
}

function ProfileModal({ profile, onClose }: { profile: Profile | null; onClose: () => void }) {
  const t = useT();
  const [f, setF] = useState({
    display_name: profile?.display_name ?? '', relationship: profile?.relationship ?? 'child', birth_year: profile?.birth_year?.toString() ?? '',
    sex: profile?.sex ?? 'unspecified', allergies: profile?.allergies.join(', ') ?? '', conditions: profile?.conditions.join(', ') ?? '',
  });
  const [guardian, setGuardian] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const by = f.birth_year ? parseInt(f.birth_year, 10) : null;
  const minor = by != null && new Date().getFullYear() - by < 18;

  const save = async () => {
    setBusy(true); setErr(null);
    const body = { display_name: f.display_name, birth_year: by, sex: f.sex, allergies: splitList(f.allergies), conditions: splitList(f.conditions) };
    try {
      if (profile) await patch(`/profiles/${profile.id}`, body);
      else await post('/profiles', { ...body, relationship: f.relationship, guardian_attestation: guardian });
      await refreshMe();
      onClose();
    } catch (e) { setErr((e as ApiError).code); } finally { setBusy(false); }
  };

  return (
    <Modal open onClose={onClose} title={profile ? profile.display_name : t('s.add_profile')}>
      <div className="flex flex-col gap-4">
        <Field label={t('a.name')}>{(id) => <Input id={id} value={f.display_name} onChange={(e) => setF({ ...f, display_name: e.target.value })} maxLength={80} data-testid="profile-name" />}</Field>
        <div className="grid grid-cols-3 gap-3">
          {!profile && <Field label={t('s.relationship')}>{(id) => (
            <Select id={id} value={f.relationship} onChange={(e) => setF({ ...f, relationship: e.target.value })}>
              {['child', 'parent', 'partner', 'other'].map((r) => <option key={r} value={r}>{r}</option>)}
            </Select>
          )}</Field>}
          <Field label={t('s.birth_year')}>{(id) => <Input id={id} inputMode="numeric" value={f.birth_year} onChange={(e) => setF({ ...f, birth_year: e.target.value.replace(/\D/g, '').slice(0, 4) })} data-testid="profile-year" />}</Field>
          <Field label={t('s.sex')}>{(id) => (
            <Select id={id} value={f.sex} onChange={(e) => setF({ ...f, sex: e.target.value })}>
              {['unspecified', 'female', 'male', 'other'].map((r) => <option key={r} value={r}>{r}</option>)}
            </Select>
          )}</Field>
        </div>
        <Field label={t('s.allergies')} hint={t('s.comma')}>{(id) => <Input id={id} value={f.allergies} onChange={(e) => setF({ ...f, allergies: e.target.value })} dir="auto" />}</Field>
        <Field label={t('s.conditions')} hint={t('s.comma')}>{(id) => <Input id={id} value={f.conditions} onChange={(e) => setF({ ...f, conditions: e.target.value })} dir="auto" />}</Field>
        {!profile && minor && <Checkbox checked={guardian} onChange={setGuardian} id="guardian">{t('s.guardian')}</Checkbox>}
        {err && <p className="text-[13px] text-emergency" role="alert">{err === 'guardian_attestation_required' ? t('s.guardian') : err}</p>}
        <div className="flex justify-end gap-2"><Button variant="ghost" onClick={onClose}>{t('c.cancel')}</Button><Button onClick={save} loading={busy} disabled={!f.display_name.trim() || (!profile && minor && !guardian)} data-testid="profile-save">{t('c.save')}</Button></div>
      </div>
    </Modal>
  );
}
