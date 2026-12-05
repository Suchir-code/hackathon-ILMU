import { useState } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import { api } from '../api';
import { keys, cents, type Job, type Key } from '../model';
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

  const paymentUnits = [
    { value: 'hour', label: t('Sejam', 'Per hour') },
    { value: 'day', label: t('Sehari', 'Per day') },
    { value: 'week', label: t('Seminggu', 'Per week') },
    { value: 'month', label: t('Sebulan', 'Per month') },
    { value: 'job', label: t('Setiap kerja', 'Per job') }
];

const paymentMethods = [
    { value: 'bank_transfer', label: t('Pindahan bank', 'Bank transfer') },
    { value: 'cash', label: t('Tunai', 'Cash') },
    { value: 'ewallet', label: t('E-dompet', 'E-wallet') },
    { value: 'other', label: t('Lain-lain', 'Other') }
];

function updateField(k: Key, value: string) {
    if (!job) return;

    onJob({
        ...job,
        terms: {
            ...job.terms,
            [k]: value || null
        },
        missing_fields: value.trim()
            ? job.missing_fields.filter(x => x !== k)
            : [...new Set([...job.missing_fields, k])],
        ambiguous_fields: job.ambiguous_fields.filter(
            x => x !== k
        )
    });

    R(false);
}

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

                {k === 'payment_unit' || k === 'payment_method' ? (
                    <select
                        value={job.terms[k] || ''}
                        onChange={e => updateField(k, e.target.value)}
                    >
                        <option value="">
                            {t('Belum dinyatakan', 'Not specified')}
                        </option>

                        {(k === 'payment_unit'
                            ? paymentUnits
                            : paymentMethods
                        ).map(option => (
                            <option
                                key={option.value}
                                value={option.value}
                            >
                                {option.label}
                            </option>
                        ))}
                    </select>
                ) : (
                    <input
                        type={
                            k === 'work_date' ||
                            k === 'payment_deadline'
                                ? 'date'
                                : k === 'start_time' ||
                                  k === 'end_time'
                                    ? 'time'
                                    : 'text'
                        }
                        inputMode={
                            k === 'payment_amount'
                                ? 'decimal'
                                : undefined
                        }
                        value={job.terms[k] || ''}
                        onChange={e =>
                            updateField(k, e.target.value)
                        }
                    />
                )}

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
                    const amount = cents(job.terms.payment_amount);

                    if (amount <= 0) {
                        throw Error(
                            t(
                                'Jumlah bayaran mesti melebihi sifar.',
                                'Payment amount must be greater than zero.'
                            )
                        );
                    }
                }

                if (
                    job.terms.payment_unit &&
                    !paymentUnits.some(
                        option => option.value === job.terms.payment_unit
                    )
                ) {
                    throw Error(
                        t(
                            'Pilih unit bayaran yang sah.',
                            'Select a valid payment unit.'
                        )
                    );
                }

                if (
                    job.terms.payment_method &&
                    !paymentMethods.some(
                        option => option.value === job.terms.payment_method
                    )
                ) {
                    throw Error(
                        t(
                            'Pilih kaedah bayaran yang sah.',
                            'Select a valid payment method.'
                        )
                    );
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

            {job.normalised_text ? (
                <blockquote>
                    {job.normalised_text}
                </blockquote>
            ) : (
                <p className="muted">
                    {t(
                        'Transkrip penuh tidak tersedia. Sila semak petikan sumber dan terma yang dikenal pasti.',
                        'Full transcript is unavailable. Review the source quotes and extracted terms.'
                    )}
                </p>
            )}
          </Card>

          {(job.warnings?.length ?? 0) > 0 && (
              <Card>
                  <h3>
                      {t(
                          'Amaran analisis',
                          'Analysis warnings'
                      )}
                  </h3>

                  <ul>
                      {job.warnings?.map((warning, index) => (
                          <li key={index}>
                              {warning}
                          </li>
                      ))}
                  </ul>

                  <p className="muted">
                      {t(
                          'Sila semak maklumat yang dikenal pasti sebelum meneruskan.',
                          'Review the extracted information before continuing.'
                      )}
                  </p>
              </Card>
          )}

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
