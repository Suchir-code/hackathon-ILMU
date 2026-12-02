import { useState } from 'react';
import { api } from '../api';
import { cents, money } from '../model';
import { useUI } from '../context/AppContext';
import { useAgreement } from '../hooks/useAgreement';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';

export function PaymentDashboard() {
  const { id, record, S, a } = useAgreement();
  const { t } = useUI();

  const [amount, A] = useState('');
  const [checked, C] = useState(false);

  const v = record?.versions.find(
    v => v.id === record.latest_confirmed_version_id
  );

  return (
    <>
      <h1>
        {t('Penjejakan bayaran', 'Payment tracking')}
      </h1>

      <Card>
        {v && record ? (
          <>
            <h2>
              RM {money(
                Math.max(
                  0,
                  cents(v.terms.payment_amount || '0') -
                  cents(record.received_amount)
                )
              )}
            </h2>

            <p>
              {t(
                'Baki belum dibayar',
                'Outstanding'
              )}
              {' · '}
              {t('Diterima', 'Received')} RM {record.received_amount}
            </p>

            <label>
              {t(
                'Jumlah bayaran diterima (RM)',
                'Total received (RM)'
              )}

              <input
                value={amount}
                onChange={e => {
                  A(e.target.value);
                  C(false);
                }}
              />
            </label>

            <label className="check">
              <input
                type="checkbox"
                checked={checked}
                onChange={e => C(e.target.checked)}
              />

              {t(
                'Saya mengesahkan bahawa bayaran telah diterima.',
                'I confirm funds have been received.'
              )}
            </label>

            <button
              disabled={!checked || a.busy}
              onClick={() =>
                a.run(async () => {
                  S(await api.payment(id, amount));
                  C(false);
                })
              }
            >
              {a.busy
                ? t(
                    'Sedang merekod bayaran...',
                    'Recording payment...'
                  )
                : t(
                    'Rekod bayaran',
                    'Record payment'
                  )}
            </button>
          </>
        ) : (
          <p>
            {t(
              'Sahkan persetujuan terlebih dahulu.',
              'Confirm agreement first.'
            )}
          </p>
        )}

        <Feedback a={a} />
      </Card>
    </>
  );
}
