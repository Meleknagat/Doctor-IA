'use client';
import Link from 'next/link';
import { ArrowRight, ShieldAlert } from 'lucide-react';
import { Badge, Button, Card, Empty, ErrorBox, PageHeader, Spinner } from '@/components/ui';
import { fmtDateTime } from '@/lib/format';
import { useApi } from '@/lib/hooks';
import { useT, type TKey } from '@/lib/i18n';
import { useSession } from '@/lib/store';

type OrganizationState = 'pending_review' | 'admin_approved' | 'admin_rejected' | 'needs_information' | 'suspended';
interface Organization {
  id: string;
  name: string;
  kind: 'clinic' | 'pharmacy';
  review_state: OrganizationState;
  created_at: string;
}

const STATE_LABELS: Record<OrganizationState, TKey> = {
  pending_review: 'org.pending_review',
  admin_approved: 'org.admin_approved',
  admin_rejected: 'org.admin_rejected',
  needs_information: 'org.needs_information',
  suspended: 'org.suspended',
};
const STATE_TONES: Record<OrganizationState, 'warn' | 'ok' | 'neutral'> = {
  pending_review: 'warn',
  admin_approved: 'ok',
  admin_rejected: 'neutral',
  needs_information: 'warn',
  suspended: 'neutral',
};

export default function PharmacyPortal() {
  const t = useT();
  const { locale } = useSession();
  const organizations = useApi<Organization[]>('/me/organizations');
  const pharmacies = organizations.data?.filter((organization) => organization.kind === 'pharmacy') ?? [];

  return (
    <>
      <PageHeader title={t('pharmacy.title')} lead={t('pharmacy.lead')}
        actions={<Link href="/organizations"><Button icon={<ArrowRight className="size-4 rtl:rotate-180" />}>{t('pharmacy.request')}</Button></Link>} />
      <div className="space-y-5" data-testid="pharmacy-workspace">
        <div className="flex items-start gap-3 rounded-2xl border border-cyan-900/15 bg-cyan-50 p-4 text-sm text-ink-700" data-testid="pharmacy-scope-notice">
          <ShieldAlert className="mt-0.5 size-5 shrink-0 text-cyan-800" aria-hidden />
          <p>{t('pharmacy.limit')}</p>
        </div>
        <Card>
          {organizations.loading ? <Spinner /> : organizations.error ? (
            <div className="p-5"><ErrorBox error={organizations.error} onRetry={organizations.reload} /></div>
          ) : !pharmacies.length ? (
            <Empty action={<Link href="/organizations"><Button>{t('pharmacy.request')}</Button></Link>}>
              {t('pharmacy.empty')}
            </Empty>
          ) : (
            <ul className="divide-y divide-ink-900/8">
              {pharmacies.map((organization) => (
                <li key={organization.id} className="flex flex-col gap-3 px-5 py-5 sm:flex-row sm:items-center">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink-900">{organization.name}</p>
                    <p className="mt-1 text-xs text-ink-500">{t('pharmacy.submitted')} · {fmtDateTime(organization.created_at, locale)}</p>
                  </div>
                  <Badge tone={STATE_TONES[organization.review_state]}>{t(STATE_LABELS[organization.review_state])}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
