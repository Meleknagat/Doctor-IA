'use client';
import Link from 'next/link';
import { FormEvent, useEffect, useState } from 'react';
import {
  ArrowDownUp, ArrowRight, Boxes, CalendarDays, History, PackagePlus,
  ShieldAlert,
} from 'lucide-react';
import { post, qs } from '@/lib/api';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useSession } from '@/lib/store';
import { fmtDateTime } from '@/lib/format';
import type { Prescription } from '@/lib/types';
import { Badge, Button, Card, CardHeader, Empty, ErrorBox, Spinner } from '@/components/ui';
import { PrescriptionMessages } from '@/components/records/PrescriptionMessages';
import { WorkspaceBackdrop } from '@/components/shell/WorkspaceBackdrop';

type OrganizationState = 'pending_review' | 'admin_approved' | 'active' | 'admin_rejected' | 'needs_information' | 'suspended';
interface Organization {
  id: string;
  name: string;
  kind: 'clinic' | 'pharmacy';
  review_state: OrganizationState;
  created_at: string;
}
interface InventoryItem {
  id: string;
  organization_id: string;
  name: string;
  strength: string | null;
  quantity_on_hand: number;
  reorder_threshold: number;
  expires_on: string | null;
}
interface StockMovement {
  id: string;
  item_id: string;
  quantity_change: number;
  resulting_quantity: number;
  reason: 'opening_balance' | 'delivery' | 'correction' | 'dispensing';
  created_at: string;
}
type MovementReason = 'delivery' | 'correction';

const STATE_LABELS: Record<OrganizationState, TKey> = {
  pending_review: 'org.pending_review',
  admin_approved: 'org.admin_approved',
  active: 'org.active',
  admin_rejected: 'org.admin_rejected',
  needs_information: 'org.needs_information',
  suspended: 'org.suspended',
};
const STATE_TONES: Record<OrganizationState, 'warn' | 'ok' | 'neutral'> = {
  pending_review: 'warn',
  admin_approved: 'ok',
  active: 'ok',
  admin_rejected: 'neutral',
  needs_information: 'warn',
  suspended: 'neutral',
};
const MOVEMENT_LABELS: Record<StockMovement['reason'], TKey> = {
  opening_balance: 'pharmacy.opening_balance',
  delivery: 'pharmacy.received',
  correction: 'pharmacy.corrected',
  dispensing: 'pharmacy.dispensed',
};

export default function PharmacyPortal() {
  const t = useT();
  const { locale } = useSession();
  const organizations = useApi<Organization[]>('/me/organizations');
  const pharmacies = organizations.data?.filter((organization) => organization.kind === 'pharmacy') ?? [];
  const available = pharmacies.filter(
    (organization) => organization.review_state !== 'admin_rejected' && organization.review_state !== 'suspended',
  );
  const availableIds = available.map((organization) => organization.id);
  const availableKey = availableIds.join('|');
  const [selectedOrganizationId, setSelectedOrganizationId] = useState('');
  const selectedOrganization = available.find((organization) => organization.id === selectedOrganizationId);
  const inventory = useApi<InventoryItem[]>(
    selectedOrganization ? `/pharmacy/inventory${qs({ organization_id: selectedOrganization.id })}` : null,
  );
  const [selectedHistoryId, setSelectedHistoryId] = useState('');
  const movements = useApi<StockMovement[]>(
    selectedOrganization && selectedHistoryId
      ? `/pharmacy/inventory/${selectedHistoryId}/movements${qs({ organization_id: selectedOrganization.id })}`
      : null,
  );
  const movementRows = movements.data?.filter((movement) => movement.item_id === selectedHistoryId) ?? [];
  const inventoryItems = inventory.data?.filter(
    (item) => item.organization_id === selectedOrganization?.id,
  ) ?? [];
  const prescriptions = useApi<Prescription[]>(
    selectedOrganization ? `/pharmacy/prescriptions${qs({ organization_id: selectedOrganization.id })}` : null,
  );
  const [selectedPrescriptionId, setSelectedPrescriptionId] = useState('');
  const selectedPrescription = prescriptions.data?.find((prescription) => prescription.id === selectedPrescriptionId) ?? null;
  const [name, setName] = useState('');
  const [strength, setStrength] = useState('');
  const [quantity, setQuantity] = useState('');
  const [threshold, setThreshold] = useState('0');
  const [expiry, setExpiry] = useState('');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<unknown>(null);
  const [adjustingItemId, setAdjustingItemId] = useState('');
  const [quantityChange, setQuantityChange] = useState('1');
  const [reason, setReason] = useState<MovementReason>('delivery');
  const [adjusting, setAdjusting] = useState(false);
  const [adjustError, setAdjustError] = useState<unknown>(null);
  const [orderBusy, setOrderBusy] = useState(false);
  const [orderError, setOrderError] = useState<unknown>(null);
  const [orderResponse, setOrderResponse] = useState('');

  useEffect(() => {
    if (selectedOrganizationId && availableKey.split('|').includes(selectedOrganizationId)) return;
    setSelectedOrganizationId(availableIds[0] ?? '');
  }, [availableKey, selectedOrganizationId]);

  useEffect(() => {
    const availablePrescriptions = prescriptions.data?.filter(
      (prescription) => prescription.organization_id === selectedOrganization?.id,
    ) ?? [];
    if (availablePrescriptions.some((prescription) => prescription.id === selectedPrescriptionId)) return;
    setSelectedPrescriptionId(availablePrescriptions[0]?.id ?? '');
  }, [prescriptions.data, selectedOrganization?.id, selectedPrescriptionId]);

  const addItem = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedOrganization || !name.trim() || quantity === '') return;
    setCreating(true);
    setCreateError(null);
    try {
      await post<InventoryItem>('/pharmacy/inventory', {
        organization_id: selectedOrganization.id,
        name,
        strength: strength || null,
        quantity_on_hand: Number(quantity),
        reorder_threshold: Number(threshold),
        expires_on: expiry || null,
      });
      setName('');
      setStrength('');
      setQuantity('');
      setThreshold('0');
      setExpiry('');
      await inventory.reload();
    } catch (error) {
      setCreateError(error);
    } finally {
      setCreating(false);
    }
  };

  const saveAdjustment = async (event: FormEvent<HTMLFormElement>, item: InventoryItem) => {
    event.preventDefault();
    if (!selectedOrganization || quantityChange === '') return;
    setAdjusting(true);
    setAdjustError(null);
    try {
      await post(`/pharmacy/inventory/${item.id}/adjust`, {
        organization_id: selectedOrganization.id,
        quantity_change: Number(quantityChange),
        reason,
      });
      setAdjustingItemId('');
      setQuantityChange('1');
      await inventory.reload();
      if (selectedHistoryId === item.id) await movements.reload();
    } catch (error) {
      setAdjustError(error);
    } finally {
      setAdjusting(false);
    }
  };

  const updatePrescription = async (action: 'accept' | 'dispense' | 'clarification' | 'reject') => {
    if (!selectedPrescription) return;
    setOrderBusy(true);
    setOrderError(null);
    try {
      const body = action === 'clarification'
        ? { content: orderResponse }
        : action === 'reject'
          ? { reason: orderResponse }
          : {};
      await post(`/pharmacy/prescriptions/${selectedPrescription.id}/${action}`, body);
      setOrderResponse('');
      await Promise.all([prescriptions.reload(), inventory.reload()]);
    } catch (error) {
      setOrderError(error);
    } finally {
      setOrderBusy(false);
    }
  };

  return (
    <div className="role-workspace relative isolate -mx-4 -my-8 min-h-[calc(100dvh-5rem)] overflow-hidden px-4 py-8 text-ink-900 md:-mx-8 md:px-8 md:py-10" data-testid="pharmacy-workspace">
      <WorkspaceBackdrop scene="pharmacy" />
      <div className="dashboard-stagger relative z-10 mx-auto max-w-7xl">
        <header className="mb-7 flex flex-col justify-between gap-5 sm:flex-row sm:items-end">
          <div>
            <p className="eyebrow flex items-center gap-2 text-brand-700">
              <span className="size-1.5 rounded-full bg-brand-500" />
              {t('pharmacy.operations')}
            </p>
            <h1 className="mt-3 font-display text-4xl leading-tight tracking-tight sm:text-5xl">{t('pharmacy.title')}</h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-600">{t('pharmacy.lead')}</p>
          </div>
          <Link href="/organizations">
            <Button variant="primary" icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('pharmacy.request')}</Button>
          </Link>
        </header>

        <div className="mb-6 grid gap-4 lg:grid-cols-[1.4fr_1fr]">
          <div className="dashboard-card flex items-start gap-3 rounded-2xl border border-brand-600/10 bg-[#eaf5ff] p-5 text-sm leading-relaxed text-ink-700" data-testid="pharmacy-scope-notice">
            <ShieldAlert className="mt-0.5 size-5 shrink-0 text-brand-700" aria-hidden />
            <div>
              <p>{t('pharmacy.limit')}</p>
              <p className="mt-2 text-xs text-ink-600">{t('pharmacy.manual_notice')}</p>
            </div>
          </div>
          <div className="dashboard-card flex items-center gap-4 rounded-2xl border border-ink-900/10 bg-white p-5 shadow-soft">
            <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-brand-600/10 text-brand-700"><Boxes className="size-5" aria-hidden /></span>
            <div>
              <p className="font-display text-2xl">{available.length}</p>
              <p className="text-xs text-ink-500">{t('org.active')}</p>
            </div>
            <span className="ms-auto text-xs text-ink-500">{pharmacies.length} {t('pharmacy.title').toLowerCase()}</span>
          </div>
        </div>

        {organizations.error ? (
          <div className="mb-6"><ErrorBox error={organizations.error} onRetry={organizations.reload} /></div>
        ) : organizations.loading ? <div className="mb-6"><Spinner /></div> : null}

        {pharmacies.length > 0 && (
          <section className="mb-6" aria-label={t('pharmacy.title')} data-testid="pharmacy-organizations">
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="font-display text-xl">{t('pharmacy.select_org')}</h2>
            </div>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {pharmacies.map((organization) => {
                const isSelected = organization.id === selectedOrganizationId;
                return availableIds.includes(organization.id) ? (
                  <button
                    key={organization.id}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => {
                      setSelectedOrganizationId(organization.id);
                      setSelectedHistoryId('');
                    }}
                    className={`dashboard-card flex items-center gap-3 rounded-2xl border p-4 text-start transition ${isSelected ? 'border-brand-500/30 bg-brand-50' : 'border-ink-900/10 bg-white hover:bg-brand-50'}`}
                    data-testid={`pharmacy-organization-${organization.id}`}
                  >
                    <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-600/10 text-brand-700"><Boxes className="size-4" aria-hidden /></span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{organization.name}</span>
                      <span className="mt-1 block text-xs text-ink-500">{t('pharmacy.submitted')} · {fmtDateTime(organization.created_at, locale)}</span>
                    </span>
                    <Badge tone={STATE_TONES[organization.review_state]}>{t(STATE_LABELS[organization.review_state])}</Badge>
                  </button>
                ) : (
                  <div key={organization.id} className="flex items-center gap-3 rounded-2xl border border-ink-900/10 bg-white p-4" data-testid={`pharmacy-organization-${organization.id}`}>
                    <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-bone-100 text-ink-500"><Boxes className="size-4" aria-hidden /></span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium text-ink-800">{organization.name}</span>
                      <span className="mt-1 block text-xs text-ink-500">{t('pharmacy.submitted')} · {fmtDateTime(organization.created_at, locale)}</span>
                    </span>
                    <Badge tone={STATE_TONES[organization.review_state]}>{t(STATE_LABELS[organization.review_state])}</Badge>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {!selectedOrganization ? (
          <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-6 shadow-soft sm:p-8" data-testid="pharmacy-locked-workspace">
            {pharmacies.length === 0 && !organizations.loading ? (
              <Empty scene="organizations" action={<Link href="/organizations"><Button>{t('pharmacy.request')}</Button></Link>}>
                {t('pharmacy.empty')}
              </Empty>
            ) : (
              <div className="mx-auto max-w-xl py-4 text-center">
                <ShieldAlert className="mx-auto size-8 text-amber-200" aria-hidden />
                <h2 className="mt-4 font-display text-2xl">{t('pharmacy.pending_title')}</h2>
                <p className="mt-2 text-sm leading-relaxed text-ink-500">{t('pharmacy.pending_operations')}</p>
              </div>
            )}
          </div>
        ) : (
          <section className="grid gap-5 xl:grid-cols-[1.2fr_.8fr]" data-testid="pharmacy-inventory">
          <Card className="xl:col-span-2" data-testid="pharmacy-prescriptions">
            <CardHeader title={t('rx.title')} eyebrow={selectedOrganization.name} />
            {prescriptions.error ? <div className="px-5 pb-4"><ErrorBox error={prescriptions.error} onRetry={prescriptions.reload} /></div> : prescriptions.loading ? <Spinner /> : !prescriptions.data?.length ? (
              <div className="px-5 pb-5 text-sm text-ink-500">{t('rx.empty')}</div>
            ) : (
              <div className="grid gap-4 px-5 pb-5 lg:grid-cols-[minmax(220px,.7fr)_minmax(0,1.3fr)]">
                <ul className="space-y-2" aria-label={t('rx.title')}>
                  {prescriptions.data.map((prescription) => (
                    <li key={prescription.id}>
                      <button
                        type="button"
                        aria-pressed={selectedPrescription?.id === prescription.id}
                        onClick={() => { setSelectedPrescriptionId(prescription.id); setOrderError(null); }}
                        className={`w-full rounded-xl border p-3 text-start transition ${selectedPrescription?.id === prescription.id ? 'border-brand-600/30 bg-brand-600/5' : 'border-ink-900/10 bg-white hover:bg-bone-50'}`}
                      >
                        <span className="block truncate text-sm font-medium text-ink-900">{prescription.items.map((line) => line.name).join(', ')}</span>
                        <span className="mt-1 block text-xs text-ink-500">{prescription.patient_name} · {prescription.status.replace(/_/g, ' ')}</span>
                      </button>
                    </li>
                  ))}
                </ul>
                {selectedPrescription ? (
                  <div className="rounded-2xl border border-ink-900/10 bg-bone-50 p-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h3 className="font-display text-xl text-ink-900">{selectedPrescription.patient_name}</h3>
                        <p className="mt-1 text-xs text-ink-500">{t('rx.prescriber')}: {selectedPrescription.clinician_name ?? '—'} · {selectedPrescription.status.replace(/_/g, ' ')}</p>
                      </div>
                      <Badge tone={selectedPrescription.status === 'dispensed' ? 'ok' : 'warn'}>{selectedPrescription.status.replace(/_/g, ' ')}</Badge>
                    </div>
                    <ul className="mt-4 space-y-2 text-sm text-ink-700">
                      {selectedPrescription.items.map((line) => (
                        <li key={line.id} className="rounded-xl border border-ink-900/8 bg-white p-3">
                          <p className="font-medium">{line.name}{line.strength ? ` · ${line.strength}` : ''} · {line.form}</p>
                          <p className="mt-1 text-xs text-ink-600">{line.dosage} · {line.route} · {line.frequency} · {line.duration} · ×{line.quantity}</p>
                        </li>
                      ))}
                    </ul>
                    {selectedPrescription.pharmacy_response && <p className="mt-3 text-sm text-ink-700">{selectedPrescription.pharmacy_response}</p>}
                    <div className="mt-4 flex flex-wrap gap-2">
                      {(selectedPrescription.status === 'sent' || selectedPrescription.status === 'clarification_answered') && (
                        <Button size="sm" loading={orderBusy} disabled={orderBusy} onClick={() => updatePrescription('accept')}>{t('rx.accept')}</Button>
                      )}
                      {selectedPrescription.status === 'accepted' && (
                        <Button size="sm" loading={orderBusy} disabled={orderBusy} onClick={() => updatePrescription('dispense')}>{t('rx.dispense')}</Button>
                      )}
                    </div>
                    {(selectedPrescription.status === 'sent' || selectedPrescription.status === 'accepted') && (
                      <div className="mt-4 grid gap-2">
                        <label className="grid gap-1.5 text-xs text-ink-600">
                          {t('rx.clarification')}
                          <textarea value={orderResponse} maxLength={1000} rows={2} onChange={(event) => setOrderResponse(event.target.value)} className="w-full rounded-xl border hairline bg-white px-3 py-2 text-sm text-ink-900" />
                        </label>
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" variant="secondary" disabled={orderBusy || !orderResponse.trim()} onClick={() => updatePrescription('clarification')}>{t('rx.clarification')}</Button>
                          {selectedPrescription.status === 'sent' && <Button size="sm" variant="secondary" disabled={orderBusy || !orderResponse.trim()} onClick={() => updatePrescription('reject')}>{t('rx.reject')}</Button>}
                        </div>
                      </div>
                    )}
                    <PrescriptionMessages prescriptionId={selectedPrescription.id} />
                  </div>
                ) : <p className="self-center text-sm text-ink-500">{t('rx.empty')}</p>}
                {orderError !== null && <div className="lg:col-span-2"><ErrorBox error={orderError} /></div>}
              </div>
            )}
          </Card>
            <div className="dashboard-card rounded-3xl border border-ink-900/10 bg-white p-5 shadow-soft sm:p-7">
              <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="eyebrow text-brand-700">{selectedOrganization.name}</p>
                  <h2 className="mt-2 font-display text-2xl">{t('pharmacy.inventory_title')}</h2>
                </div>
              </div>
              {inventory.error ? <ErrorBox error={inventory.error} onRetry={inventory.reload} /> : inventory.loading ? <Spinner /> : !inventoryItems.length ? (
                <div className="rounded-2xl border border-dashed border-ink-900/15 bg-bone-50" data-testid="pharmacy-inventory-empty">
                  <Empty scene="inventory">{t('pharmacy.inventory_empty')}</Empty>
                </div>
              ) : (
                <ul className="divide-y divide-white/10" data-testid="pharmacy-inventory-list">
                  {inventoryItems.map((item) => {
                    const isOut = item.quantity_on_hand === 0;
                    const isLow = !isOut && item.quantity_on_hand <= item.reorder_threshold;
                    const isExpired = !!item.expires_on && item.expires_on < new Date().toISOString().slice(0, 10);
                    return (
                      <li key={item.id} className="py-4" data-testid={`pharmacy-item-${item.id}`}>
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-600/10 text-brand-700"><PackagePlus className="size-4" aria-hidden /></span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium">{item.name}</span>
                            <span className="mt-1 block text-xs text-ink-500">{item.strength || t('pharmacy.stock')}</span>
                          </span>
                          <span className="text-end">
                            <span className="block font-display text-2xl tabular">{item.quantity_on_hand}</span>
                            <span className="text-[11px] text-ink-500">{t('pharmacy.stock')}</span>
                          </span>
                          {isExpired ? <Badge tone="bad">{t('pharmacy.expired')}</Badge> : isOut ? <Badge tone="bad">{t('pharmacy.out')}</Badge> : isLow ? <Badge tone="warn">{t('pharmacy.low')}</Badge> : <Badge tone="ok">{t('org.admin_approved')}</Badge>}
                        </div>
                        <div className="mt-3 flex flex-wrap items-center gap-2 ps-13">
                          <span className="text-xs text-ink-500">{t('pharmacy.threshold')}: {item.reorder_threshold}</span>
                          {item.expires_on && <span className="inline-flex items-center gap-1 text-xs text-ink-500"><CalendarDays className="size-3.5" aria-hidden />{item.expires_on}</span>}
                          <button
                            type="button"
                            className="ms-auto inline-flex items-center gap-1.5 rounded-full border border-ink-900/10 px-3 py-1.5 text-xs text-brand-700 transition hover:bg-brand-600/5"
                            aria-expanded={adjustingItemId === item.id}
                            onClick={() => {
                              setAdjustingItemId(adjustingItemId === item.id ? '' : item.id);
                              setAdjustError(null);
                            }}
                          >
                            <ArrowDownUp className="size-3.5" aria-hidden /> {t('pharmacy.adjust')}
                          </button>
                          <button
                            type="button"
                            className="inline-flex items-center gap-1.5 rounded-full border border-ink-900/10 px-3 py-1.5 text-xs text-ink-600 transition hover:bg-brand-600/5"
                            aria-expanded={selectedHistoryId === item.id}
                            onClick={() => setSelectedHistoryId(selectedHistoryId === item.id ? '' : item.id)}
                          >
                            <History className="size-3.5" aria-hidden /> {t('pharmacy.history')}
                          </button>
                        </div>
                        {adjustingItemId === item.id && (
                          <form className="mt-4 grid gap-3 rounded-2xl border border-ink-900/10 bg-bone-50 p-4 sm:grid-cols-[1fr_1fr_auto]" onSubmit={(event) => saveAdjustment(event, item)}>
                            <label className="grid gap-1.5 text-xs text-ink-600">
                              {t('pharmacy.quantity')}
                              <input aria-label={t('pharmacy.quantity')} type="number" step="1" required value={quantityChange} onChange={(event) => setQuantityChange(event.target.value)} className="h-10 rounded-xl border hairline bg-white px-3 text-sm text-ink-900" />
                            </label>
                            <label className="grid gap-1.5 text-xs text-ink-600">
                              {t('pharmacy.correction')}
                              <select aria-label={t('pharmacy.correction')} value={reason} onChange={(event) => setReason(event.target.value as MovementReason)} className="h-10 rounded-xl border hairline bg-white px-3 text-sm text-ink-900">
                                <option value="delivery">{t('pharmacy.delivery')}</option>
                                <option value="correction">{t('pharmacy.correction')}</option>
                              </select>
                            </label>
                            <Button className="self-end" size="sm" loading={adjusting}>{t('pharmacy.save_adjustment')}</Button>
                            {adjustError !== null && <div className="sm:col-span-3"><ErrorBox error={adjustError} /></div>}
                          </form>
                        )}
                        {selectedHistoryId === item.id && (
                          <div className="mt-3 rounded-2xl border border-ink-900/10 bg-bone-50 p-4" data-testid={`pharmacy-history-${item.id}`}>
                            <h3 className="text-xs font-medium text-ink-800">{t('pharmacy.history')}</h3>
                            {movements.error ? <div className="mt-2"><ErrorBox error={movements.error} onRetry={movements.reload} /></div> : movements.loading ? <div className="mt-2"><Spinner /></div> : !movementRows.length ? (
                              <p className="mt-2 text-xs text-ink-500">{t('pharmacy.no_history')}</p>
                            ) : (
                              <ul className="mt-2 divide-y divide-white/10">
                                {movementRows.map((movement) => (
                                  <li key={movement.id} className="flex items-center gap-3 py-2 text-xs">
                                    <span className="flex-1 text-ink-600">{t(MOVEMENT_LABELS[movement.reason])} · {fmtDateTime(movement.created_at, locale)}</span>
                                    <span className="tabular text-ink-900">{movement.quantity_change > 0 ? '+' : ''}{movement.quantity_change}</span>
                                    <span className="tabular text-ink-500">→ {movement.resulting_quantity}</span>
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            <div className="dashboard-card h-fit rounded-3xl border border-brand-600/10 bg-gradient-to-br from-[#eaf5ff] to-white p-5 shadow-soft sm:p-7">
              <div className="flex items-center gap-2 text-brand-700">
                <PackagePlus className="size-4" aria-hidden />
                <span className="eyebrow">{t('pharmacy.add_item')}</span>
              </div>
              <h2 className="mt-2 font-display text-2xl">{t('pharmacy.add_item')}</h2>
              <form className="mt-5 grid gap-3" onSubmit={addItem} data-testid="pharmacy-add-item-form">
                <label className="grid gap-1.5 text-xs text-ink-600">
                  {t('pharmacy.product_name')}
                  <input aria-label={t('pharmacy.product_name')} required maxLength={160} value={name} onChange={(event) => setName(event.target.value)} className="h-11 rounded-xl border hairline bg-white px-3 text-sm text-ink-900 placeholder:text-ink-400" />
                </label>
                <label className="grid gap-1.5 text-xs text-ink-600">
                  {t('pharmacy.strength')}
                  <input aria-label={t('pharmacy.strength')} maxLength={80} value={strength} onChange={(event) => setStrength(event.target.value)} className="h-11 rounded-xl border hairline bg-white px-3 text-sm text-ink-900 placeholder:text-ink-400" />
                </label>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="grid gap-1.5 text-xs text-ink-600">
                    {t('pharmacy.quantity')}
                    <input aria-label={t('pharmacy.quantity')} type="number" min="0" max="1000000000" step="1" required value={quantity} onChange={(event) => setQuantity(event.target.value)} className="h-11 rounded-xl border hairline bg-white px-3 text-sm text-ink-900" />
                  </label>
                  <label className="grid gap-1.5 text-xs text-ink-600">
                    {t('pharmacy.threshold')}
                    <input aria-label={t('pharmacy.threshold')} type="number" min="0" max="1000000000" step="1" value={threshold} onChange={(event) => setThreshold(event.target.value)} className="h-11 rounded-xl border hairline bg-white px-3 text-sm text-ink-900" />
                  </label>
                </div>
                <label className="grid gap-1.5 text-xs text-ink-600">
                  {t('pharmacy.expiry')}
                  <input aria-label={t('pharmacy.expiry')} type="date" value={expiry} onChange={(event) => setExpiry(event.target.value)} className="h-11 rounded-xl border hairline bg-white px-3 text-sm text-ink-900" />
                </label>
                {createError !== null && <ErrorBox error={createError} />}
                <Button className="mt-1 w-full" variant="clay" loading={creating} icon={<PackagePlus className="size-4" aria-hidden />}>{t('pharmacy.add')}</Button>
              </form>
              <p className="mt-4 text-xs leading-relaxed text-ink-500">{t('pharmacy.manual_notice')}</p>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
