
import { Link } from 'react-router-dom';
import type { Agreement } from '../model';
import { Card } from './Card';
import { StatusBadge } from './StatusBadge';
import { useUI } from '../context/AppContext';

export function JobCard({ x }: { x: Agreement }) {
  const { t } = useUI();

  return (
    <Card>
      <StatusBadge status={x.status} />

      <h2>
        {x.versions.at(-1)?.terms.job_title ||
          t('Kerja tanpa tajuk', 'Untitled job')}
      </h2>

      <p>
        RM {x.versions.at(-1)?.terms.payment_amount || '—'}
      </p>

      <Link to={`/agreements/${x.id}`}>
        {t('Lihat persetujuan', 'View agreement')} →
      </Link>

      {x.latest_confirmed_version_id &&
          x.status !== 'cancelled' && (
              <p>
                  <Link
                      to={`/agreements/${x.id}/payments`}
                  >
                      {t(
                          'Jejak bayaran',
                          'Track payment'
                      )} →
                  </Link>
              </p>
          )}

    </Card>
  );
}
