'use client';
import Link from 'next/link';
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowUp, Captions, CaptionsOff, FileText, Flag, Mic, MicOff, Plus, Volume2, VolumeX, Waypoints } from 'lucide-react';
import { ApiError, post, get } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useProfile, useSession, type Quality } from '@/lib/store';
import { useAvatar, performanceChannel } from '@/lib/avatar/controller';
import { speak, unlockAudio, type Utterance } from '@/lib/voice/tts';
import { VoiceSession, browserSttSupported, pickEngine, type VoiceError } from '@/lib/voice/session';
import type { Assessment, Consultation, Message, Persona, Progress, Report, Safety, SystemStatus, TurnOut } from '@/lib/types';
import { ClinicStage } from '@/components/three/ClinicStage';
import type { ClinicPhase } from '@/components/three/ClinicScene';
import type { AvatarId } from '@/components/three/DoctorAvatar';
import { AssessmentView } from '@/components/consult/AssessmentView';
import { SafetyTakeover } from '@/components/consult/SafetyTakeover';
import { BodyMap2D } from '@/components/body/BodyMap2D';
import { Badge, Button, ErrorBox, Modal, Select, Spinner, Tabs, TriageBadge, cx } from '@/components/ui';

const STATE_KEY: Record<string, TKey> = { IDLE: 'k.idle', LISTENING: 'k.listening', PROCESSING: 'k.processing', SPEAKING: 'k.speaking', INTERRUPTED: 'k.interrupted', ERROR: 'k.error' };
const respLang = (l: string) => (l === 'tn' ? 'ar' : ['fr', 'en', 'ar'].includes(l) ? l : 'fr');

function ConsultationInner() {
  const t = useT();
  const router = useRouter();
  const params = useSearchParams();
  const idParam = params.get('id');
  const guidedReport = params.get('flow') === 'gastroai';
  const { me, locale, muted, setMuted, captions, setCaptions, quality, setQuality, profileId, setProfile } = useSession();
  const profile = useProfile();
  const status = useApi<SystemStatus>('/system/status');
  const personas = useApi<Persona[]>('/consultations/personas');
  const avatarState = useAvatar((s) => s.state);

  // setup
  const [personaId, setPersonaId] = useState<AvatarId>('nour');
  const [language, setLanguage] = useState<'auto' | 'fr' | 'en' | 'ar' | 'tn'>('auto');
  const [mode, setMode] = useState<'voice' | 'text'>('text');
  // session
  const [consult, setConsult] = useState<Consultation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [phase, setPhase] = useState<ClinicPhase>('reception');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [safety, setSafety] = useState<Safety | null>(null);
  const [takeover, setTakeover] = useState(false);
  const [assessment, setAssessment] = useState<Assessment | null>(null);
  const [caption, setCaption] = useState('');
  const [interim, setInterim] = useState('');
  const [text, setText] = useState('');
  const [bodyOpen, setBodyOpen] = useState(false);
  const [regions, setRegions] = useState<string[]>([]);
  const [voiceOn, setVoiceOn] = useState(false);
  const [voiceErr, setVoiceErr] = useState<VoiceError | null>(null);
  const [reportBusy, setReportBusy] = useState(false);
  const [loadingExisting, setLoadingExisting] = useState(!!idParam);

  const utt = useRef<Utterance | null>(null);
  const voice = useRef<VoiceSession | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const consultRef = useRef<Consultation | null>(null);
  consultRef.current = consult;
  const busyRef = useRef(false);
  const turnSeq = useRef(0);
  const persistReport = useCallback(async (consultationId: string) => {
    setReportBusy(true);
    try {
      return await post<Report>('/reports', { consultation_id: consultationId });
    } finally {
      setReportBusy(false);
    }
  }, []);

  const persona = personas.data?.find((p) => p.id === (consult?.persona_id ?? personaId));
  const lang = respLang(consult?.language ?? (language === 'auto' ? locale : language));
  const ttsServer = !!status.data?.tts.available;
  const voiceConsent = !!me?.consents.voice?.granted;
  const browserSttAllowed = !!me?.consents.browser_stt?.granted;
  const engine = status.data ? pickEngine(status.data.stt.available, browserSttAllowed) : 'none';
  const active = consult?.status === 'active';
  const sttName = STT_NAMES[status.data?.stt.provider ?? ''] ?? status.data?.stt.provider ?? '';

  // ── load an existing consultation (resume or read-only) ───────────────────
  useEffect(() => {
    if (!idParam || consultRef.current?.id === idParam) { setLoadingExisting(false); return; }
    let cancel = false;
    get<Consultation>(`/consultations/${idParam}`).then((c) => {
      if (cancel) return;
      setConsult(c);
      setMessages(c.messages ?? []);
      setProgress(c.progress);
      setPersonaId((c.persona_id as AvatarId) || 'nour');
      setAssessment(c.frame?.assessment ?? null);
      if (c.profile_id !== profileId) setProfile(c.profile_id);
      setPhase('consultation');
    }).catch(setError).finally(() => !cancel && setLoadingExisting(false));
    return () => { cancel = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idParam]);

  useEffect(() => { scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' }); }, [messages, assessment, interim]);

  // stop everything on unmount
  useEffect(() => () => { utt.current?.stop(); voice.current?.stop(); useAvatar.getState().reset(); performanceChannel.clear(); }, []);

  // ── speech out ───────────────────────────────────────────────────────────
  const say = useCallback(async (line: string) => {
    if (!line) return;
    utt.current?.stop();
    const av = useAvatar.getState();
    av.transition('SPEAKING', 'say');
    voice.current?.setAssistantSpeaking(true);
    setCaption(line);
    const p = persona?.voice;
    const u = speak(line, { lang, gender: p?.gender, pitch: p?.pitch, rate: p?.rate, muted: useSession.getState().muted, serverAvailable: ttsServer });
    utt.current = u;
    const r = await u.done;
    if (utt.current === u) utt.current = null;
    voice.current?.setAssistantSpeaking(false);
    if (r !== 'stopped') {
      useAvatar.getState().transition(voice.current?.active ? 'LISTENING' : 'IDLE', 'said');
      setTimeout(() => setCaption((c) => (c === line ? '' : c)), 2500);
    }
  }, [lang, persona, ttsServer]);

  const spoken = (m: Message, a?: Assessment | null) => {
    if (m.meta?.kind === 'assessment' && a) return `${a.triage.headline} ${a.next_steps[0] ?? ''}`;
    return m.text;
  };

  // ── turns ────────────────────────────────────────────────────────────────
  const sendTurn = useCallback(async (raw: string, inputMode: 'text' | 'voice' | 'bodymap' = 'text', regs: string[] = []) => {
    const c = consultRef.current;
    const value = raw.trim();
    if (!c || c.status !== 'active' || busyRef.current || (!value && !regs.length)) return;
    busyRef.current = true;
    turnSeq.current++;
    setBusy(true);
    setError(null);
    setInterim('');
    utt.current?.stop();
    voice.current?.setPaused(true);
    useAvatar.getState().transition('PROCESSING', 'turn');
    const optimistic: Message = { id: `local-${Date.now()}`, seq: 0, role: 'patient', text: value || `[${regs.join(', ')}]`, input_mode: inputMode, meta: regs.length ? { regions: regs } : {}, at: new Date().toISOString() };
    let reportId: string | null = null;
    setMessages((m) => [...m, optimistic]);
    try {
      const r = await post<TurnOut>(`/consultations/${c.id}/turn`, { text: value, input_mode: inputMode, regions: regs });
      setMessages((m) => [...m, ...r.messages]);
      setProgress(r.progress);
      setSafety(r.safety);
      const next = { ...c, status: r.status, triage_level: r.safety.level, language: (r as unknown as { frame: { language: string } }).frame?.language ?? c.language };
      setConsult(next);
      if (r.assessment) setAssessment(r.assessment);
      if (guidedReport && r.status === 'completed') stopVoice();
      if (guidedReport && r.status === 'completed' && r.assessment) {
        try {
          reportId = (await persistReport(c.id)).id;
        } catch (reportError) {
          setError(reportError);
        }
      }
      const av = useAvatar.getState();
      av.setExpression(r.safety.level === 'emergency' || r.safety.level === 'urgent' ? 'concern' : 'warm');
      if (r.safety.halt) setTakeover(true);
      busyRef.current = false;
      setBusy(false);
      voice.current?.setPaused(false);
      // speak the reply; a newer turn (or barge-in) supersedes the rest of this queue
      const my = ++turnSeq.current;
      if (reportId) {
        router.push(`/reports?id=${reportId}`);
      } else {
        for (const m of r.messages) {
          if (turnSeq.current !== my) break;
          await say(spoken(m, r.assessment));
        }
      }
    } catch (e) {
      setError(e);
      useAvatar.getState().transition('ERROR', 'turn-failed');
      setMessages((m) => m.filter((x) => x.id !== optimistic.id));
      if (inputMode === 'text') setText(value);
    } finally {
      if (busyRef.current) {
        busyRef.current = false;
        setBusy(false);
        voice.current?.setPaused(false);
      }
    }
  }, [guidedReport, persistReport, router, say]);

  const begin = async () => {
    if (!profile) return;
    unlockAudio();
    setError(null);
    setBusy(true);
    try {
      const c = await post<Consultation>('/consultations', {
        profile_id: profile.id,
        persona_id: personaId,
        language,
        mode,
        question_limit: guidedReport ? 10 : 16,
        guided_report: guidedReport,
      });
      setConsult(c);
      setMessages(c.messages ?? []);
      setProgress(c.progress);
      setPhase('transition');
      router.replace(`/consultation?id=${c.id}${guidedReport ? '&flow=gastroai' : ''}`, { scroll: false });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  const arrived = useCallback(() => {
    setPhase('consultation');
    const c = consultRef.current;
    if (!c || c.status !== 'active') return;
    const opener = c.messages?.[0];
    useAvatar.getState().setExpression('warm');
    if (opener && (c.messages?.length ?? 0) === 1) {
      void say(opener.text).then(() => { if (c.mode === 'voice') void startVoice(); });
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [say]);

  const finish = async () => {
    const c = consultRef.current;
    if (!c) return;
    setBusy(true);
    try {
      const r = await post<{ assessment: Assessment; status: Consultation['status']; message?: Message }>(`/consultations/${c.id}/finish`);
      setAssessment(r.assessment);
      setConsult({ ...c, status: r.status });
      stopVoice();
      let reportId: string | null = null;
      if (guidedReport && r.status === 'completed') {
        try {
          reportId = (await persistReport(c.id)).id;
        } catch (reportError) {
          setError(reportError);
        }
      }
      if (reportId) {
        router.push(`/reports?id=${reportId}`);
        return;
      }
      if (r.message) { setMessages((m) => [...m, r.message!]); await say(spoken(r.message, r.assessment)); }
      if (reportId) router.push(`/reports?id=${reportId}`);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  const createReport = async () => {
    const c = consultRef.current;
    if (!c) return;
    try {
      const r = await persistReport(c.id);
      router.push(`/reports?id=${r.id}`);
    } catch (e) { setError(e); }
  };

  const acknowledge = async () => {
    setTakeover(false);
    if (consultRef.current) await post(`/consultations/${consultRef.current.id}/acknowledge-safety`).catch(() => undefined);
  };

  // ── voice in ─────────────────────────────────────────────────────────────
  const startVoice = useCallback(async () => {
    if (voice.current?.active) return;
    unlockAudio();
    setVoiceErr(null);
    const s = new VoiceSession({
      lang: consultRef.current?.language ?? lang,
      serverStt: !!status.data?.stt.available,
      browserSttAllowed,
      onTranscript: (txt, meta) => { void sendTurn(txt, 'voice'); void meta; },
      onInterim: setInterim,
      onSpeechStart: () => { if (useAvatar.getState().state !== 'SPEAKING') useAvatar.getState().transition('LISTENING', 'vad'); },
      onBargeIn: () => { turnSeq.current++; utt.current?.stop(); useAvatar.getState().transition('INTERRUPTED', 'barge-in'); },
      onLevel: (l) => { performanceChannel.userLevel = l; },
      onError: (e) => { setVoiceErr(e); if (e === 'mic_denied' || e === 'mic_unavailable' || e === 'stt_unavailable') { setVoiceOn(false); voice.current = null; } },
      onBusy: (b) => { if (b) useAvatar.getState().transition('PROCESSING', 'stt'); },
    });
    const ok = await s.start();
    if (ok) {
      voice.current = s;
      setVoiceOn(true);
      if (useAvatar.getState().state === 'IDLE') useAvatar.getState().transition('LISTENING', 'mic-on');
    }
  }, [browserSttAllowed, lang, sendTurn, status.data]);

  const stopVoice = () => {
    voice.current?.stop();
    voice.current = null;
    setVoiceOn(false);
    setInterim('');
    if (useAvatar.getState().state === 'LISTENING') useAvatar.getState().transition('IDLE', 'mic-off');
  };

  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant');
  const chips = active && !busy && lastAssistant?.meta?.chips ? lastAssistant.meta.chips : null;
  const canFinish = active && messages.some((m) => m.role === 'patient');
  const avatarId = (consult?.persona_id as AvatarId) || personaId;

  if (loadingExisting) return <Spinner />;

  return (
    <div className="-mx-4 md:-mx-8 -my-8 grid lg:grid-cols-[minmax(0,1.3fr)_minmax(360px,1fr)] lg:h-[calc(100dvh-64px-29px)] bg-bone-50">
      {/* ── stage ─────────────────────────────────────────── */}
      <div className="relative h-[46vh] min-h-[320px] lg:h-full overflow-hidden" data-avatar-state={avatarState}>
        <ClinicStage avatar={avatarId} phase={phase} onArrive={arrived} className="absolute inset-0" />
        <div className="absolute top-4 start-4 flex items-center gap-2 pointer-events-none">
          <span className="inline-flex items-center gap-2 rounded-full bg-ink-900/80 backdrop-blur text-bone-50 text-[12px] ps-2.5 pe-3 h-8" data-testid="avatar-state">
            <span className={cx('size-2 rounded-full', avatarState === 'SPEAKING' ? 'bg-bone-50 animate-pulse' : avatarState === 'LISTENING' ? 'bg-clay-400 animate-pulse' : avatarState === 'PROCESSING' ? 'bg-ink-300 animate-pulse' : avatarState === 'ERROR' ? 'bg-emergency' : 'bg-routine')} />
            {persona?.name ?? ''} · {t(STATE_KEY[avatarState])}
          </span>
        </div>
        <div className="absolute top-4 end-4 flex items-center gap-1.5">
          <IconBtn label={muted ? t('k.unmute') : t('k.mute')} onClick={() => { setMuted(!muted); if (!muted) utt.current?.stop(); }}>{muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}</IconBtn>
          <IconBtn label={t('k.captions')} onClick={() => setCaptions(!captions)} pressed={captions}>{captions ? <Captions className="size-4" /> : <CaptionsOff className="size-4" />}</IconBtn>
          <select aria-label={t('k.quality')} value={quality} onChange={(e) => setQuality(e.target.value as Quality)} className="h-8 rounded-full bg-ink-900/70 backdrop-blur text-bone-50 text-[12px] px-2.5 border-0">
            {(['auto', 'high', 'low', 'off'] as const).map((q) => <option key={q} value={q}>{t('k.quality')}: {t(`k.q.${q}`)}</option>)}
          </select>
        </div>
        {captions && caption && (
          <div className="absolute inset-x-0 bottom-0 p-4 md:p-6 pointer-events-none" aria-live="polite">
            <p dir={lang === 'ar' ? 'rtl' : 'ltr'} className="mx-auto max-w-2xl text-center text-[15px] md:text-[17px] leading-snug text-bone-50 bg-ink-950/70 backdrop-blur rounded-2xl px-4 py-2.5" data-testid="caption">{caption}</p>
          </div>
        )}
        {phase === 'transition' && <div className="absolute inset-x-0 bottom-6 text-center eyebrow text-ink-700">…</div>}
      </div>

      {/* ── conversation / setup ─────────────────────────── */}
      <aside className="flex flex-col min-h-0 border-s hairline bg-bone-100">
        {!consult ? (
          <div className="flex-1 overflow-y-auto scroll-thin p-6 md:p-8 animate-rise">
            <div className="eyebrow text-clay-600 mb-2">{t('nav.consultation')}</div>
            <h1 className="font-display text-[2rem] leading-tight text-ink-900 mb-1">{t('k.choose')}</h1>
            <p className="text-[13.5px] text-ink-500 mb-5">{t('k.persona_note')}</p>
            <div className="grid grid-cols-3 gap-2 mb-6" role="radiogroup" aria-label={t('k.choose')}>
              {(personas.data ?? []).map((p) => (
                <button key={p.id} role="radio" aria-checked={personaId === p.id} onClick={() => setPersonaId(p.id as AvatarId)} data-testid={`persona-${p.id}`}
                  className={cx('rounded-2xl border p-3 text-start transition', personaId === p.id ? 'border-ink-900 bg-ink-900 text-bone-50' : 'hairline bg-bone-50 hover:border-ink-400')}>
                  <div className="font-display text-xl">{p.name}</div>
                  <div className={cx('text-[12px] mt-0.5', personaId === p.id ? 'text-bone-200' : 'text-ink-400')}>{p.tone[lang] ?? p.tone.en}</div>
                </button>
              ))}
            </div>
            <div className="grid sm:grid-cols-2 gap-4">
              <label className="flex flex-col gap-1.5 text-[13px] text-ink-700 font-medium">{t('k.for')}
                <Select value={profileId ?? ''} onChange={(e) => setProfile(e.target.value)} data-testid="consult-profile">
                  {me?.profiles.map((p) => <option key={p.id} value={p.id}>{p.display_name}{p.relationship !== 'self' ? ` (${p.relationship})` : ''}</option>)}
                </Select>
              </label>
              <label className="flex flex-col gap-1.5 text-[13px] text-ink-700 font-medium">{t('k.lang')}
                <Select value={language} onChange={(e) => setLanguage(e.target.value as typeof language)} data-testid="consult-language">
                  <option value="auto">{t('k.auto')}</option><option value="fr">Français</option><option value="en">English</option><option value="ar">العربية</option><option value="tn">Tounsi (beta → العربية)</option>
                </Select>
              </label>
            </div>
            <div className="mt-5 flex items-center justify-between gap-4">
              <span className="text-[13px] text-ink-700 font-medium">{t('k.mode')}</span>
              <Tabs value={mode} onChange={setMode} items={[{ id: 'text', label: t('k.text') }, { id: 'voice', label: t('k.voice') }]} />
            </div>
            {mode === 'voice' && (engine === 'none' || !voiceConsent) && (
              <p className="mt-3 text-[13px] text-soon bg-soon-bg rounded-xl px-3 py-2">
                {t('k.voice_unavail')} {!voiceConsent || (!browserSttAllowed && browserSttSupported()) ? <Link href="/settings" className="underline">{t('nav.settings')}</Link> : null}
              </p>
            )}
            {mode === 'voice' && engine !== 'none' && voiceConsent && (
              <p className="mt-3 text-[12.5px] text-ink-400">{t('k.stt_engine')}: {engine === 'server' ? `${sttName} (self-hosted)` : 'Web Speech API (browser)'}</p>
            )}
            <ErrorBox error={error} />
            <Button size="lg" variant="clay" className="w-full mt-6" onClick={begin} loading={busy} disabled={!profile || !personas.data} data-testid="begin-consultation">{t('k.begin')}</Button>
            <p className="mt-5 text-[12.5px] text-ink-400">{t('c.not_doctor')}</p>
          </div>
        ) : (
          <>
            <div className="px-5 py-3 border-b hairline flex items-center gap-3 bg-bone-50/70">
              <div className="min-w-0 flex-1">
                <div className="text-[14px] text-ink-900 font-medium truncate">{consult.chief_complaint || t('nav.consultation')}</div>
                {progress && progress.total > 0 && (
                  <div className="flex items-center gap-2 mt-1" title={t('k.progress')}>
                    <div className="h-1 flex-1 max-w-40 rounded-full bg-ink-900/10 overflow-hidden"><div className="h-full bg-clay-500 transition-[width]" style={{ width: `${Math.round((progress.covered / progress.total) * 100)}%` }} /></div>
                    <span className="text-[11.5px] text-ink-400 tabular">{progress.covered}/{progress.total}</span>
                  </div>
                )}
              </div>
              <TriageBadge level={safety?.level ?? consult.triage_level} />
            </div>

            {safety && !safety.halt && (safety.level === 'urgent') && (
              <div className="px-5 py-3 bg-urgent-bg text-urgent text-[13.5px] border-b border-urgent/20" role="alert">{safety.headline}</div>
            )}

            <div ref={scroller} className="flex-1 overflow-y-auto scroll-thin px-5 py-5 flex flex-col gap-3" aria-live="polite" data-testid="transcript">
              {messages.map((m) => <Bubble key={m.id} m={m} />)}
              {interim && <div className="self-end max-w-[85%] rounded-2xl rounded-ee-md px-4 py-2.5 text-[14.5px] bg-ink-900/40 text-bone-50 italic">{interim}…</div>}
              {busy && <div className="self-start text-[13px] text-ink-400 animate-pulse">{t('k.processing')}…</div>}
              {assessment && (
                <div className="mt-3 rounded-2xl bg-bone-50 border hairline p-5 shadow-soft">
                  <div className="eyebrow text-clay-600 mb-3">{t('k.assessment')}</div>
                  <AssessmentView a={assessment} compact />
                </div>
              )}
              {!active && consult.status === 'escalated' && !assessment && safety && (
                <div className="rounded-2xl bg-emergency-bg border border-emergency/30 p-4 text-[14px] text-emergency">{safety.headline}</div>
              )}
            </div>

            <ErrorBox error={error} onRetry={() => setError(null)} />
            {voiceErr && <p className="px-5 py-2 text-[12.5px] text-soon bg-soon-bg">{voiceErr === 'mic_denied' ? t('k.mic_denied') : voiceErr === 'no_speech' ? '…' : t('k.voice_unavail')}</p>}

            <div className="border-t hairline bg-bone-50/80 p-3 md:p-4">
              {active ? (
                <>
                  {chips && (
                    <div className="flex flex-wrap gap-1.5 mb-2.5" data-testid="chips">
                      {chips.map((c) => <button key={c} onClick={() => sendTurn(c, 'text')} className="h-8 px-3 rounded-full border hairline bg-white text-[13px] text-ink-800 hover:border-ink-600">{c}</button>)}
                    </div>
                  )}
                  <form onSubmit={(e) => { e.preventDefault(); const v = text; setText(''); void sendTurn(v, 'text'); }} className="flex items-end gap-2">
                    <IconBtn label={t('k.bodymap')} onClick={() => setBodyOpen(true)} light><Waypoints className="size-4" /></IconBtn>
                    <textarea value={text} onChange={(e) => setText(e.target.value)} rows={1} maxLength={2000} placeholder={t('k.type')} aria-label={t('k.type')} data-testid="consult-input"
                      onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); (e.currentTarget.form as HTMLFormElement).requestSubmit(); } }}
                      dir="auto" className="flex-1 resize-none field-sizing-content min-h-10 rounded-2xl border hairline bg-white px-4 py-2 text-[15px] max-h-32 outline-none focus:border-clay-400" />
                    <IconBtn label={voiceOn ? 'Stop microphone' : t('k.mic')} onClick={() => (voiceOn ? stopVoice() : startVoice())} pressed={voiceOn} disabled={engine === 'none' || !voiceConsent} light data-testid="mic">
                      {voiceOn ? <Mic className="size-4 text-clay-600" /> : <MicOff className="size-4" />}
                    </IconBtn>
                    <button type="submit" disabled={busy || !text.trim()} aria-label={t('c.send')} className="size-10 shrink-0 rounded-full bg-ink-900 text-bone-50 grid place-items-center disabled:opacity-40" data-testid="consult-send"><ArrowUp className="size-4" /></button>
                  </form>
                  <div className="flex items-center justify-between mt-2.5">
                    <span className="text-[11.5px] text-ink-400">{voiceOn ? `${t('k.listening')} · ${engine === 'server' ? sttName : 'Web Speech'}` : ''}</span>
                    <Button size="sm" variant="secondary" onClick={finish} disabled={!canFinish || busy} icon={<Flag className="size-3.5" />} data-testid="consult-finish">{t('k.finish')}</Button>
                  </div>
                </>
              ) : (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[13px] text-ink-500 me-auto">{t('k.ended')}</span>
                  {(assessment || consult.status === 'escalated') && <Button variant="clay" onClick={createReport} loading={reportBusy} icon={<FileText className="size-4" />} data-testid="create-report">{t('k.create_report')}</Button>}
                  <Link href="/consultation" onClick={() => { setConsult(null); setMessages([]); setAssessment(null); setSafety(null); setPhase('reception'); }}><Button variant="secondary" icon={<Plus className="size-4" />}>{t('k.new')}</Button></Link>
                </div>
              )}
            </div>
          </>
        )}
      </aside>

      {takeover && safety && <SafetyTakeover safety={safety} onAcknowledge={acknowledge} />}

      <Modal open={bodyOpen} onClose={() => setBodyOpen(false)} title={t('k.bodymap')}>
        <BodyMap2D value={regions} onChange={setRegions} />
        <div className="flex justify-end gap-2 mt-4">
          <Button variant="ghost" onClick={() => setBodyOpen(false)}>{t('c.cancel')}</Button>
          <Button onClick={() => { setBodyOpen(false); const r = regions; setRegions([]); void sendTurn(text, 'bodymap', r); setText(''); }} disabled={!regions.length} data-testid="bodymap-send">{t('c.send')}</Button>
        </div>
      </Modal>
    </div>
  );
}

function Bubble({ m }: { m: Message }) {
  const mine = m.role === 'patient';
  const isSafety = m.role === 'safety' || m.meta?.kind === 'safety';
  if (m.meta?.kind === 'assessment') return null; // rendered as a structured card
  return (
    <div className={cx('max-w-[85%] rounded-2xl px-4 py-2.5 text-[14.5px] leading-relaxed whitespace-pre-line animate-rise', mine ? 'self-end rounded-ee-md bg-ink-900 text-bone-50' : isSafety ? 'self-start bg-emergency-bg text-emergency border border-emergency/30' : 'self-start rounded-es-md bg-bone-50 border hairline text-ink-900')} dir="auto" data-role={m.role}>
      {m.text}
      {m.meta?.regions && m.meta.regions.length > 0 && <div className="mt-1"><Badge tone="clay">{m.meta.regions.join(' · ')}</Badge></div>}
      {mine && m.input_mode === 'voice' && <Mic className="inline size-3 ms-1.5 opacity-60" aria-label="voice" />}
    </div>
  );
}

const STT_NAMES: Record<string, string> = { onnx_whisper: 'Whisper · onnxruntime', faster_whisper: 'faster-whisper' };

function IconBtn({ label, onClick, children, pressed, disabled, light, ...rest }: { label: string; onClick: () => void; children: React.ReactNode; pressed?: boolean; disabled?: boolean; light?: boolean; 'data-testid'?: string }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} title={label} aria-pressed={pressed} disabled={disabled} {...rest}
      className={cx('size-10 lg:size-9 shrink-0 rounded-full grid place-items-center transition disabled:opacity-35', light ? 'border hairline bg-white text-ink-700 hover:bg-bone-200' : 'bg-ink-900/70 backdrop-blur text-bone-50 hover:bg-ink-900', pressed && light && '!border-clay-400 !bg-clay-300/25')}>
      {children}
    </button>
  );
}

export default function ConsultationPage() {
  return <Suspense fallback={<Spinner />}><ConsultationInner /></Suspense>;
}
