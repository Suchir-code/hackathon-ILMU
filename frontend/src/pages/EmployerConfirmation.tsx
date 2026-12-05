import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../api';
import type { Version } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { TermsView } from '../components/TermsView';

export function EmployerConfirmation() {
  const { token = '' } = useParams();

  const [v, V] = useState<Version | null>(null);
  const [comment, C] = useState('');
  const [done, D] = useState<
    '' | 'acknowledged' | 'correction_requested'
  >('');

  const a = useAction();
  const { t } = useUI();

  useEffect(() => {
    a.run(async () =>
      V((await api.publicGet(token)).version)
    );
  }, [token]);

  return (
    <div className="narrow">
      <Card>
        <h1>
          {t(
            'Semak persetujuan yang dikongsi',
            'Review shared agreement'
          )}
        </h1>

        {done ? (
          <p role="status">
            {done === 'acknowledged'
              ? t(
                  'Akuan penerimaan telah direkodkan.',
                  'Acknowledgement recorded.'
                )
              : t(
                  'Permintaan pembetulan telah dihantar.',
                  'Correction requested.'
                )}
          </p>
        ) : v && (
          <>
            <p>
              {t('Versi', 'Version')} {v.version_number}
            </p>

            <TermsView terms={v.terms} />

            <label>
              {t(
                'Permintaan pembetulan',
                'Correction request'
              )}

              <textarea
                value={comment}
                onChange={e => C(e.target.value)}
                placeholder={t(
                  'Nyatakan butiran yang perlu dibetulkan...',
                  'Specify the details that need correction...'
                )}
              />
            </label>

            <button
              disabled={a.busy}
              onClick={() =>
                a.run(async () => {
                  await api.confirm(
                    token,
                    'acknowledge',
                    ''
                  );

                  D('acknowledged');
                })
              }
            >
              {t(
                'Akui terma persetujuan',
                'Acknowledge terms'
              )}
            </button>

            <button
              className="secondary"
              disabled={a.busy || !comment.trim()}
              onClick={() =>
                a.run(async () => {
                  await api.confirm(
                    token,
                    'request_correction',
                    comment
                  );

                  D('correction_requested');
                })
              }
            >
              {t(
                'Minta pembetulan',
                'Request correction'
              )}
            </button>
          </>
        )}

        <Feedback a={a} />
      </Card>
    </div>
  );
}
