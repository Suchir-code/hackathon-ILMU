import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';

import type {
  Agreement,
  OutstandingPayment,
} from '../model';

import { StatusBadge } from '../components/StatusBadge';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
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
      sum +
      Math.max(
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

  function formatAmount(
    amount: string | number | null | undefined
  ) {
    if (amount == null) return '—';

    return `RM ${Number(amount).toLocaleString(
      'en-MY',
      {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }
    )}`;
  }

  return (
    <div className="dj-dashboard">

      {/* Page heading */}

      <section className="dj-dashboard-heading">

        <div>

          <h1>
            {t('Kerja saya', 'My work')}
          </h1>

          <p>
            {t(
              'Urus persetujuan dan pantau bayaran kerja anda.',
              'Manage your agreements and keep track of your payments.'
            )}
          </p>

        </div>

        <Link
          className="button dj-new-offer"
          to="/jobs/new"
        >

          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            aria-hidden="true"
          >
            <path d="M12 5v14M5 12h14" />
          </svg>

          {t('Tawaran baharu', 'New offer')}

        </Link>

      </section>

      <Feedback a={a} />

      {/* Financial overview */}

      <section
        className="dj-financial-overview"
        aria-label={t(
          'Ringkasan bayaran',
          'Payment overview'
        )}
      >

        <div className="dj-balance-heading">

          <div>

            <p className="dj-balance-label">
              {t(
                'Jumlah baki belum dibayar',
                'Total outstanding'
              )}
            </p>

            <div className="dj-balance-amount">
              {paymentsLoaded
                ? formatAmount(totalOutstanding)
                : '—'}
            </div>

          </div>

          <div className="dj-balance-icon">

            <svg
              width="26"
              height="26"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <rect
                x="3"
                y="5"
                width="18"
                height="14"
                rx="2"
              />
              <path d="M3 10h18M7 15h3" />
            </svg>

          </div>

        </div>

        <div className="dj-dashboard-metrics">

          <div className="dj-dashboard-metric">

            <span className="dj-metric-value">
              {items.length}
            </span>

            <span className="dj-metric-label">
              {t(
                'Persetujuan',
                'Agreements'
              )}
            </span>

          </div>

          <div className="dj-dashboard-metric">

            <span className="dj-metric-value">
              {paymentsLoaded
                ? payments.length
                : '—'}
            </span>

            <span className="dj-metric-label">
              {t(
                'Bayaran belum selesai',
                'Unsettled payments'
              )}
            </span>

          </div>

          <div className="dj-dashboard-metric">

            <span
              className={`dj-metric-value ${
                overdueCount > 0
                  ? 'dj-overdue-value'
                  : ''
              }`}
            >
              {paymentsLoaded
                ? overdueCount
                : '—'}
            </span>

            <span className="dj-metric-label">
              {t(
                'Bayaran lewat',
                'Overdue payments'
              )}
            </span>

          </div>

        </div>

      </section>

      {/* Outstanding payments */}

      <section className="dj-dashboard-section">

        <div className="dj-section-heading">

          <div>

            <h2>
              {t(
                'Bayaran belum selesai',
                'Outstanding payments'
              )}
            </h2>

            <p>
              {t(
                'Pantau bayaran yang masih belum diterima.',
                'Keep track of payments you have yet to receive.'
              )}
            </p>

          </div>

          {paymentsLoaded && (
            <span className="dj-record-count">
              {payments.length}{' '}
              {t('rekod', 'records')}
            </span>
          )}

        </div>

        {!paymentsLoaded ? (

          <div className="dj-dashboard-empty">

            <p>
              {a.busy
                ? t(
                    'Memuatkan bayaran...',
                    'Loading payments...'
                  )
                : t(
                    'Ringkasan bayaran belum tersedia.',
                    'Payment overview is not yet available.'
                  )}
            </p>

          </div>

        ) : payments.length === 0 ? (

          <div className="dj-dashboard-empty">

            <svg
              width="28"
              height="28"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <circle cx="12" cy="12" r="9" />
              <path d="m8 12 3 3 5-6" />
            </svg>

            <h3>
              {t(
                'Tiada bayaran tertunggak',
                'No outstanding payments'
              )}
            </h3>

            <p>
              {t(
                'Bayaran yang belum selesai akan dipaparkan di sini.',
                'Any unsettled payments will appear here.'
              )}
            </p>

          </div>

        ) : (

          <div className="dj-payment-list">

            {payments.map(p => (

              <Link
                className="dj-payment-row"
                key={p.agreement_id}
                to={`/agreements/${p.agreement_id}/payments`}
              >

                <div className="dj-payment-info">

                  <h3>
                    {p.job_title ||
                      t(
                        'Kerja tanpa tajuk',
                        'Untitled job'
                      )}
                  </h3>

                  <StatusBadge
                    status={p.payment_status}
                  />

                </div>

                <div className="dj-payment-balance">

                  <span>
                    {t('Baki', 'Outstanding')}
                  </span>

                  <strong>
                    {formatAmount(
                      p.outstanding_amount
                    )}
                  </strong>

                </div>

                <svg
                  className="dj-payment-arrow"
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="m9 6 6 6-6 6" />
                </svg>

              </Link>

            ))}

          </div>

        )}

      </section>

      {/* Saved agreements */}

      <section className="dj-dashboard-section">

        <div className="dj-section-heading">

          <div>

            <h2>
              {t(
                'Persetujuan saya',
                'My agreements'
              )}
            </h2>

            <p>
              {t(
                'Semua rekod kerja yang telah anda simpan.',
                'All your saved work agreements in one place.'
              )}
            </p>

          </div>

          <button
            type="button"
            className="secondary dj-refresh"
            disabled={a.busy}
            onClick={() => a.run(loadDashboard)}
          >

            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.7"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M20 7v5h-5" />
              <path d="M4 17v-5h5" />
              <path d="M6 8a7 7 0 0 1 12-2l2 6M4 12l2 6a7 7 0 0 0 12-2" />
            </svg>

            {t('Muat semula', 'Refresh')}

          </button>

        </div>

        {!items.length && !a.busy && !a.error && (

          <div className="dj-dashboard-empty dj-agreement-empty">

            <svg
              width="32"
              height="32"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
              <path d="M14 2v6h6M8 13h8M8 17h5" />
            </svg>

            <h3>
              {t(
                'Belum ada persetujuan',
                'No agreements yet'
              )}
            </h3>

            <p>
              {t(
                'Mulakan dengan menyemak tawaran kerja pertama anda.',
                'Start by reviewing your first job offer.'
              )}
            </p>

            <Link
              className="button dj-new-offer"
              to="/jobs/new"
            >
              {t(
                'Semak tawaran kerja',
                'Review a job offer'
              )}
              {' →'}
            </Link>

          </div>

        )}

        <div className="dj-agreement-grid">

          {items.map(x => (
            <JobCard key={x.id} x={x} />
          ))}

        </div>

      </section>

    </div>
  );
}
