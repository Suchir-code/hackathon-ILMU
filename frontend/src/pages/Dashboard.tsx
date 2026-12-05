import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import type {
    Agreement,
    OutstandingPayment
} from '../model';
import { StatusBadge } from '../components/StatusBadge';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { JobCard } from '../components/JobCard';

export function Dashboard() {
  const [items, S] = useState<Agreement[]>([]);
  const [payments, P] =
    useState<OutstandingPayment[]>([]);
  const [paymentsLoaded, PL] = useState(false);
  const a = useAction();
  const { t } = useUI();

  async function loadDashboard() {
      S(await api.list());

      PL(false);

      P(await api.outstandingPayments());

      PL(true);
  }

  useEffect(() => {
      a.run(loadDashboard);
  }, []);

  const totalOutstanding = payments.reduce(
      (sum, p) =>
          sum + Math.max(
              0,
              Math.round(
                  Number(p.outstanding_amount || 0) * 100
              )
          ),
      0
  ) / 100;

  const overdueCount = payments.filter(
      p => p.payment_status === 'overdue'
  ).length;

  return (
    <>
      <div className="hero">
        <div>
          <span className="eyebrow">
            {t('RUANG PEKERJA', 'WORKER SPACE')}
          </span>

          <h1>
            {t(
              'Kerja dengan yakin.',
              'Work with confidence.'
            )}
          </h1>

          <p>
            {t(
              'Semak tawaran sebelum bersetuju.',
              'Review offers before agreeing.'
            )}
          </p>

          <Link className="button" to="/jobs/new">
            + {t('Semak tawaran', 'New job offer')}
          </Link>
        </div>

        <h2>
            {t(
                'Ringkasan bayaran',
                'Payment overview'
            )}
        </h2>

        {paymentsLoaded ? (
            <>
                <div className="grid">
                    <Card>
                        <small className="muted">
                            {t(
                                'Jumlah baki belum dibayar',
                                'Total outstanding'
                            )}
                        </small>

                        <h1>
                            RM {totalOutstanding.toFixed(2)}
                        </h1>
                    </Card>

                    <Card>
                        <small className="muted">
                            {t(
                                'Bayaran belum selesai',
                                'Outstanding payments'
                            )}
                        </small>

                        <h1>{payments.length}</h1>
                    </Card>

                    <Card>
                        <small className="muted">
                            {t(
                                'Bayaran lewat',
                                'Overdue payments'
                            )}
                        </small>

                        <h1 style={{ color: '#b91c1c' }}>
                            {overdueCount}
                        </h1>
                    </Card>
                </div>

                {payments.length > 0 && (
                    <Card>
                        <h3>
                            {t(
                                'Bayaran yang memerlukan perhatian',
                                'Payments requiring attention'
                            )}
                        </h3>

                        {payments.map(p => (
                            <div key={p.agreement_id}>
                                <StatusBadge
                                    status={p.payment_status}
                                />

                                <h3>
                                    {p.job_title ||
                                        t(
                                            'Kerja tanpa tajuk',
                                            'Untitled job'
                                        )}
                                </h3>

                                <p>
                                    {t('Baki', 'Outstanding')}
                                    {': '}
                                    {p.outstanding_amount == null
                                        ? '—'
                                        : `RM ${Number(
                                            p.outstanding_amount
                                        ).toFixed(2)}`}
                                </p>

                                <Link
                                    to={`/agreements/${p.agreement_id}/payments`}
                                >
                                    {t(
                                        'Lihat bayaran',
                                        'View payment'
                                    )} →
                                </Link>

                                <hr />
                            </div>
                        ))}
                    </Card>
                )}
            </>
        ) : (
            <p className="muted">
                {t(
                    'Ringkasan bayaran belum tersedia.',
                    'Payment overview is not yet available.'
                )}
            </p>
        )}

        <Card>
          <small>
            {t('PERSETUJUAN', 'AGREEMENTS')}
          </small>

          <h1>{items.length}</h1>

          <p>
            {t('Rekod disimpan', 'Saved records')}
          </p>
        </Card>
      </div>

      <div
          style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '12px'
          }}
      >
          <h2>
              {t('Persetujuan saya', 'My agreements')}
          </h2>

          <button
              className="secondary"
              disabled={a.busy}
              onClick={() => a.run(loadDashboard)}
          >
              {t('Muat semula', 'Refresh')}
          </button>
      </div>

      <Feedback a={a} />

      {!items.length && !a.busy && (
        <Card>
          {t(
            'Tiada persetujuan lagi.',
            'No agreements yet.'
          )}
        </Card>
      )}

      <div className="grid">
        {items.map(x => (
          <JobCard key={x.id} x={x} />
        ))}
      </div>
    </>
  );
}
