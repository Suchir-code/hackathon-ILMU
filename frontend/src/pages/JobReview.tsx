import { useState } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import { api } from '../api';
import { keys, cents, type Job } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { Copy } from '../components/CopyButton';
import { ScamWarning } from '../components/ScamWarning';

export function JobReview({
  job,
  onJob
}: {
  job: Job | null;
  onJob: (j: Job) => void;
}) {
  const [reviewed, R] = useState(false);
  const [message, M] = useState('');
  const [mode, Mode] = useState('clarification');
  const [instructions, I] = useState('');

  const a = useAction();
  const nav = useNavigate();
  const { label, lang, t } = useUI();

  if (!job) return <Navigate to="/jobs/new" />;

  return (
    <>
      <small>02 / 04</small>

      <h1>
        {t('Semak butiran kerja', 'Review job details')}
      </h1>

      <div className="layout">
        <Card>
          <h2>
            {t(
              'Terma yang dikenal pasti',
              'Extracted terms'
            )}
          </h2>

          <div className="grid">
            {keys.map(k => (
              <label key={k}>
                {label(k)}

                {(
                  !job.terms[k] ||
                  job.ambiguous_fields.includes(k)
                ) && (
                  <span className="missing">
                    {job.ambiguous_fields.includes(k)
                      ? t('Tidak jelas', 'Ambiguous')
                      : job.missing_fields.includes(k)
                        ? t('Tiada maklumat', 'Missing')
                        : t('Tidak dinyatakan', 'Not provided')}
                  </span>
                )}

                <input
                  value={job.terms[k] || ''}
                  onChange={e => {
                    onJob({
                      ...job,
                      terms: {
                        ...job.terms,
                        [k]: e.target.value || null
                      },
                      ambiguous_fields:
                        job.ambiguous_fields.filter(
                          x => x !== k
                        )
                    });

                    R(false);
                  }}
                />

                {job.source_references[k] && (
                  <small>
                    {t('Sumber', 'Source')}: 
                    “{job.source_references[k]}”
                  </small>
                )}
              </label>
            ))}
          </div>

          <label className="check">
            <input
              type="checkbox"
              checked={reviewed}
              onChange={e => R(e.target.checked)}
            />

            {t(
              'Saya telah menyemak dan membetulkan butiran ini.',
              'I reviewed and corrected these details.'
            )}
          </label>

          <button
            disabled={!reviewed || a.busy}
            onClick={() =>
              a.run(async () => {
                if (!job.terms.job_title?.trim()) {
                  throw Error(
                    t(
                      'Tajuk kerja diperlukan.',
                      'Job title required.'
                    )
                  );
                }

                if (job.terms.payment_amount) {
                  cents(job.terms.payment_amount);
                }

                const record = await api.create(job);

                nav(`/agreements/${record.id}`);
              })
            }
          >
            {a.busy
              ? t('Sedang diproses…', 'Processing…')
              : t(
                  'Cipta draf yang telah disemak →',
                  'Create reviewed draft →'
                )}
          </button>
        </Card>

        <div>
          <Card>
            <h3>
              {t('Mesej asal', 'Original message')}
            </h3>

            <blockquote>
              {job.normalised_text}
            </blockquote>
          </Card>

          <ScamWarning risk={job.risk} />

          <Card>
            <h3>
              {t(
                'Dapatkan penjelasan atau berunding',
                'Clarify or negotiate'
              )}
            </h3>

            <select
              value={mode}
              onChange={e => Mode(e.target.value)}
            >
              <option value="clarification">
                {t('Penjelasan', 'Clarification')}
              </option>

              <option value="negotiation">
                {t('Rundingan', 'Negotiation')}
              </option>
            </select>

            <label>
              {t(
                'Terma yang diminta',
                'Requested terms'
              )}

              <textarea
                value={instructions}
                onChange={e => I(e.target.value)}
              />
            </label>

            <button
              disabled={a.busy}
              onClick={() =>
                a.run(async () =>
                  M(
                    (
                      await api.clarify(
                        job,
                        lang,
                        mode,
                        instructions
                      )
                    ).message
                  )
                )
              }
            >
              {t('Jana mesej', 'Generate message')}
            </button>

            {message && (
              <>
                <textarea
                  aria-label={t(
                    'Mesej yang boleh disunting',
                    'Editable message'
                  )}
                  value={message}
                  onChange={e => M(e.target.value)}
                />

                <Copy value={message} />
              </>
            )}
          </Card>
        </div>
      </div>

      <Feedback a={a} />
    </>
  );
}
