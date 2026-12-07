import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, demo } from '../api';
import { useUI } from '../context/AppContext';
import { useAgreement } from '../hooks/useAgreement';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { TermsView } from '../components/TermsView';
import { Copy } from '../components/CopyButton';

export function AgreementDetail() {
  const { id, record, S, a } = useAgreement();
  const [link, L] = useState('');
  const { t } = useUI();

  const statusLabels: Record<string, string> = {
    draft: t(
      'Draf',
      'Draft'
    ),
    awaiting_confirmation: t(
      'Menunggu pengesahan',
      'Awaiting confirmation'
    ),
    confirmation_recorded: t(
      'Pengesahan direkodkan',
      'Confirmation recorded'
    ),
    acknowledgement_submitted: t(
      'Akuan penerimaan dihantar',
      'Acknowledgement submitted'
    ),
    revision_pending: t(
      'Pindaan belum selesai',
      'Revision pending'
    ),
    cancelled: t(
      'Dibatalkan',
      'Cancelled'
    )
  };

  if (!record) return <Feedback a={a} />;

  const v = record.versions.at(-1)!;

  return (
    <>
      <small>03 / 04</small>

      <h1>
        {v.terms.job_title}
      </h1>

      <span className="pill">
        {statusLabels[record.status] ||
          record.status.replaceAll('_', ' ')}
      </span>

      <div className="layout">
        <Card>
          <h2>
            {t('Persetujuan', 'Agreement')} · v{v.version_number}
          </h2>

          <TermsView terms={v.terms} />

          <button
            className="secondary"
            onClick={() => window.print()}
          >
            {t('Cetak ringkasan', 'Print summary')}
          </button>
        </Card>

        <div>
          <Card>
            <h3>
              {t(
                'Pengesahan majikan',
                'Employer confirmation'
              )}
            </h3>

            <button
              disabled={
                  a.busy ||
                  ![
                      'draft',
                      'revision_pending'
                  ].includes(record.status)
              }              

              onClick={() =>
                a.run(async () => {
                  const r = await api.link(id);

                  L(
                      r.confirm_url ||
                      `${window.location.origin}/confirm/${r.token}`
                  );

                  S(await api.detail(id));
                })
              }
            >
              {t(
                'Jana pautan pengesahan',
                'Generate confirmation link'
              )}
            </button>

            {link && (
              <>
                <input
                  readOnly
                  value={link}
                  aria-label={t(
                    'Pautan pengesahan',
                    'Confirmation link'
                  )}
                />

                <Copy value={link} />

                {demo ? (
                    <Link to={new URL(link).pathname}>
                        {t(
                            'Buka halaman pengesahan',
                            'Open confirmation page'
                        )}
                    </Link>
                ) : (
                    <a
                        href={link}
                        target="_blank"
                        rel="noopener noreferrer"
                    >
                        {t(
                            'Buka halaman pengesahan',
                            'Open confirmation page'
                        )}
                    </a>
                )}

                {demo && (
                  <p>
                    {t(
                      'Pautan demo hanya berfungsi dalam tab yang sedang digunakan ini.',
                      'Demo link works only in this running tab.'
                    )}
                  </p>
                )}
              </>
            )}

            {record.status === 'awaiting_confirmation' && (
                <>
                    <p className="muted">
                        {t(
                            'Menunggu pihak pengupah menyemak persetujuan.',
                            'Waiting for the hiring party to review the agreement.'
                        )}
                    </p>

                    <button
                        className="secondary"
                        disabled={a.busy}
                        onClick={() =>
                            a.run(async () => {
                                S(await api.detail(id));
                            })
                        }
                    >
                        {t(
                            'Muat semula status',
                            'Refresh status'
                        )}
                    </button>
                </>
            )}
            
            {record.confirmation && (
              <p>
                {record.confirmation.method === 'demo platform'
                  ? t('Platform demo', 'Demo platform')
                  : record.confirmation.method}
                {' · '}
                {record.confirmation.confirmed_at}
              </p>
            )}

            <p className="muted">
              {t(
                'Pengesahan tidak mengesahkan identiti atau menjamin bahawa persetujuan ini boleh dikuatkuasakan di sisi undang-undang.',
                'Confirmation does not verify identity or guarantee legal enforceability.'
              )}
            </p>
          </Card>

          <Card>
            <h3>
              {t(
                'Pantau persetujuan',
                'Monitor agreement'
              )}
            </h3>

            <Link
              className="button"
              to={`/agreements/${id}/changes`}
            >
              {t(
                'Bandingkan mesej baharu',
                'Compare new message'
              )}
            </Link>

            <Link
              className="button secondary"
              to={`/agreements/${id}/history`}
            >
              {t(
                'Sejarah versi',
                'Version history'
              )}
            </Link>

            <Link to={`/agreements/${id}/payments`}>
              {t(
                'Penjejakan bayaran',
                'Payment tracking'
              )}
            </Link>
          </Card>
        </div>
      </div>

      <Feedback a={a} />
    </>
  );
}
