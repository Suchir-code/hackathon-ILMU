import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { updateSample, diff, type Comparison } from '../model';
import { useUI } from '../context/AppContext';
import { useAgreement } from '../hooks/useAgreement';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { AgreementComparison } from '../components/AgreementComparison';

export function ChangeComparison() {
  const { id, record, a } = useAgreement();
  const { t, translate } = useUI();

  const [text, T] = useState('');
  const [comparison, C] = useState<Comparison | null>(null);
  const [approved, A] = useState(false);

  const nav = useNavigate();

  const base = record?.versions.find(
    v => v.id === record.latest_confirmed_version_id
  );

  return (
    <>
      <small>04 / 04</small>

      <h1>
        {t(
          'Bandingkan perubahan persetujuan',
          'Compare agreement changes'
        )}
      </h1>

      <Card>
        {!base ? (
          <p>
            {t(
              'Persetujuan yang telah disahkan diperlukan.',
              'A confirmed agreement is required.'
            )}
          </p>
        ) : (
          <>
            <label>
              {t(
                'Mesej baharu daripada majikan',
                'New employer message'
              )}

              <textarea
                value={text}
                placeholder={t(
                  'Tampal mesej baharu daripada majikan...',
                  'Paste the new employer message...'
                )}
                onChange={e => {
                  T(e.target.value);
                  C(null);
                  A(false);
                }}
              />
            </label>

            <button
              className="secondary"
              onClick={() => {
                T(updateSample);
                C(null);
                A(false);
              }}
            >
              {t('Gunakan contoh', 'Use example')}
            </button>

            <button
              disabled={!text.trim() || a.busy}
              onClick={() =>
                a.run(async () => {
                  C(await api.compare(id, text));
                  A(false);
                })
              }
            >
              {a.busy
                ? t(
                    'Sedang membandingkan...',
                    'Comparing...'
                  )
                : t(
                    'Bandingkan perubahan',
                    'Compare changes'
                  )}
            </button>
          </>
        )}
      </Card>

      {base && comparison && (
        <Card>
          <h2>
            {diff(
              base.terms,
              comparison.proposed_terms
            ).length}{' '}
            {t(
              'perubahan yang dicadangkan',
              'proposed changes'
            )}
          </h2>

          <p className="alert">
            {translate(comparison.explanation)}
          </p>

          <AgreementComparison
            base={base}
            comparison={comparison}
          />

          <label className="check">
            <input
              type="checkbox"
              checked={approved}
              onChange={e => A(e.target.checked)}
            />

            {t(
              'Saya telah menyemak perubahan yang dicadangkan.',
              'I reviewed the proposed changes.'
            )}
          </label>

          <button
            disabled={
              !approved ||
              a.busy ||
              !diff(
                base.terms,
                comparison.proposed_terms
              ).length
            }
            onClick={() =>
              a.run(async () => {
                await api.revise(id, comparison);
                nav(`/agreements/${id}`);
              })
            }
          >
            {t(
              'Cipta pindaan untuk pengesahan semula',
              'Create revision for renewed confirmation'
            )}
          </button>

          <p>
            {t(
              'Versi asal yang telah disahkan kekal tanpa perubahan.',
              'Original confirmed version remains unchanged.'
            )}
          </p>
        </Card>
      )}

      <Feedback a={a} />
    </>
  );
}
