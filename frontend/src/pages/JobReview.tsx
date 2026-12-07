import { useState } from 'react';
import {
  Link,
  useNavigate,
  Navigate
} from 'react-router-dom';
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
  
  const steps = [
    t('Tawaran', 'Submit'),
    t('Semakan', 'Review'),
    t('Persetujuan', 'Agreement'),
    t('Pengesahan', 'Confirm'),
  ];

  const fieldsToReview = keys.filter(
    k =>
      job.missing_fields.includes(k) ||
      job.ambiguous_fields.includes(k)
  );

  const fieldGroups = [
    {
      title: t('Maklumat kerja', 'Job information'),
      fields: [
        'job_title',
        'job_description',
        'hiring_party',
        'work_location',
      ],
    },
    {
      title: t('Jadual kerja', 'Work schedule'),
      fields: [
        'work_date',
        'start_time',
        'end_time',
      ],
    },
    {
      title: t('Upah dan bayaran', 'Pay and payment'),
      fields: [
        'payment_amount',
        'payment_unit',
        'currency',
        'payment_method',
        'payment_deadline',
      ],
    },
    {
      title: t(
        'Tanggungjawab dan terma lain',
        'Responsibilities and other terms'
      ),
      fields: keys.filter(
        k => ![
          'job_title',
          'job_description',
          'hiring_party',
          'work_location',
          'work_date',
          'start_time',
          'end_time',
          'payment_amount',
          'payment_unit',
          'currency',
          'payment_method',
          'payment_deadline',
        ].includes(k)
      ),
    },
  ];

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
    <div className="dj-review">

      <Link
        className="dj-back-link"
        to="/jobs/new"
      >
        <span aria-hidden="true">←</span>

        {t(
          'Kembali ke tawaran kerja',
          'Back to job offer'
        )}
      </Link>

      <ol
        className="dj-progress"
        aria-label={t(
          'Kemajuan persetujuan',
          'Agreement progress'
        )}
      >
        {steps.map((step, index) => (
          <li
            key={index}
            className={
              index === 1
                ? 'is-current'
                : index < 1
                  ? 'is-completed'
                  : ''
            }
            aria-current={
              index === 1
                ? 'step'
                : undefined
            }
          >
            <span
              className="dj-progress-line"
              aria-hidden="true"
            />

            <span>
              {index < 1 ? '✓' : `${index + 1}.`}
              {' '}
              {step}
            </span>
          </li>
        ))}
      </ol>

      <div className="dj-review-heading">

        <h1>
          {t(
            'Semak butiran kerja anda',
            'Review your job details'
          )}
        </h1>

        <p>
          {t(
            'Semak maklumat yang dikenal pasti oleh ILMU AI. Betulkan sebarang kesilapan sebelum mencipta persetujuan.',
            'Review the information extracted by ILMU AI. Correct any inaccuracies before creating your agreement.'
          )}
        </p>

      </div>

      {fieldsToReview.length > 0 && (

        <section className="dj-review-alert">

          <svg
            width="22"
            height="22"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            strokeLinecap="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" />
            <path d="M12 8v4M12 16h.01" />
          </svg>

          <div>

            <h3>
              {t(
                'Maklumat memerlukan perhatian',
                'Some details need your attention'
              )}
            </h3>

            <p>
              {fieldsToReview
                .map(k => label(k))
                .join(', ')}
            </p>

            <small>
              {t(
                'Semak atau dapatkan penjelasan sebelum meneruskan.',
                'Review or clarify these details before continuing.'
              )}
            </small>

          </div>

        </section>

      )}

      <div className="layout dj-review-layout">


        <Card>
          <h2>
            {t(
              'Terma yang dikenal pasti',
              'Extracted terms'
            )}
          </h2>

          <div className="dj-field-groups">

            {fieldGroups.map(group => (

              <section
                className="dj-field-group"
                key={group.title}
              >

                <h3>{group.title}</h3>

                <div className="grid dj-review-fields">

                  {keys
                    .filter(k => group.fields.includes(k))
                    .map(k => (

                      <label
                        key={k}
                        className={
                          job.ambiguous_fields.includes(k) ||
                          job.missing_fields.includes(k)
                            ? 'dj-field-attention'
                            : ''
                        }
                      >
                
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
              </section>
            ))}
          </div>

          <label className="check dj-review-confirmation">

            <input
              type="checkbox"
              checked={reviewed}
              onChange={e => R(e.target.checked)}
            />

            <span>

              <strong>
                {t(
                  'Saya telah menyemak butiran kerja ini.',
                  'I have reviewed these job details.'
                )}
              </strong>

              <small>
                {t(
                  'Saya telah membetulkan sebarang maklumat yang tidak tepat sebelum meneruskan.',
                  'I have corrected any inaccurate information before continuing.'
                )}
              </small>

            </span>

          </label>

          <button
            type="button"
            className="dj-create-agreement"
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
            <span>
              {a.busy
                ? t(
                    'Sedang mencipta draf...',
                    'Creating draft...'
                  )
                : t(
                    'Cipta draf persetujuan',
                    'Create agreement draft'
                  )}
            </span>

            {!a.busy && (
              <span aria-hidden="true">→</span>
            )}
          </button>
        </Card>

        <aside className="dj-review-sidebar">
          <Card>
              <h3>
                {t('Mesej asal', 'Original message')}
            </h3>

            {job.normalised_text ? (
                <blockquote className="dj-original-message">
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
                'Perlukan penjelasan?',
                'Need clarification?'
              )}
            </h3>

            <p className="dj-clarification-description">
              {t(
                'Tanya pihak yang menawarkan kerja tentang maklumat yang belum jelas atau cadangkan terma baharu.',
                'Ask the hiring party about unclear details or propose different terms.'
              )}
            </p>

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
        </aside>
      </div>

      <Feedback a={a} />
    </div>
  );
}
