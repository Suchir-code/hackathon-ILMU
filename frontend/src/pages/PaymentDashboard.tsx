import {
    useState,
    useEffect,
    useRef
} from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../api';
import {
    cents,
    type PaymentRecord
} from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { StatusBadge } from '../components/StatusBadge';

export function PaymentDashboard() {
    const { id = '' } = useParams();
    const { t } = useUI();
    const a = useAction();

    const [payment, P] =
        useState<PaymentRecord | null>(null);

    const [amount, A] = useState('');
    const [note, N] = useState('');
    const [checked, C] = useState(false);
    const [saved, Saved] = useState(false);
    const [needsRefresh, Refresh] = useState(false);

    const submitting = useRef(false);

    async function loadPayment() {
        P(await api.getPayment(id));
        Refresh(false);
        C(false);
    }

    useEffect(() => {
        P(null);
        A('');
        N('');
        C(false);
        Saved(false);
        Refresh(false);

        a.run(loadPayment);
    }, [id]);

    const expected = Number(
        payment?.expected_amount ?? 0
    );

    const received = Number(
        payment?.received_amount ?? 0
    );

    const progress = expected > 0
        ? Math.min(
            100,
            Math.max(0, received / expected * 100)
        )
        : 0;

    const formatMoney = (
        value?: string | null
    ) => value == null
        ? '—'
        : `RM ${Number(value).toFixed(2)}`;

    const units: Record<string, string> = {
        hour: t('Sejam', 'Per hour'),
        day: t('Sehari', 'Per day'),
        week: t('Seminggu', 'Per week'),
        month: t('Sebulan', 'Per month'),
        job: t('Setiap kerja', 'Per job')
    };

    return (
        <>
            <h1>
                {t(
                    'Penjejakan bayaran',
                    'Payment tracking'
                )}
            </h1>

            <button
                className="secondary"
                disabled={a.busy}
                onClick={() => a.run(loadPayment)}
            >
                {t(
                    'Muat semula',
                    'Refresh'
                )}
            </button>

            {payment && (
                <>
                    <Card>
                        <StatusBadge
                            status={payment.payment_status}
                        />

                        <small className="muted">
                            {t(
                                'Baki belum dibayar',
                                'Outstanding balance'
                            )}
                        </small>

                        <h1>
                            {payment.outstanding_amount == null
                                ? '—'
                                : formatMoney(
                                    String(Math.max(
                                        0,
                                        Number(
                                            payment.outstanding_amount
                                        )
                                    ))
                                )}
                        </h1>

                        <div className="grid">
                            <div>
                                <small className="muted">
                                    {t(
                                        'Bayaran dipersetujui',
                                        'Agreed payment'
                                    )}
                                </small>

                                <h2>
                                    {formatMoney(
                                        payment.expected_amount
                                    )}
                                </h2>

                                {payment.payment_unit && (
                                    <small>
                                        {units[
                                            payment.payment_unit
                                        ] ||
                                        payment.payment_unit}
                                    </small>
                                )}
                            </div>

                            <div>
                                <small className="muted">
                                    {t(
                                        'Jumlah diterima',
                                        'Total received'
                                    )}
                                </small>

                                <h2>
                                    {formatMoney(
                                        payment.received_amount
                                    )}
                                </h2>
                            </div>
                        </div>

                        <progress
                            value={progress}
                            max={100}
                            style={{
                                width: '100%',
                                accentColor: '#15803d'
                            }}
                        />

                        <p className="muted">
                            {progress.toFixed(0)}%{' '}
                            {t(
                                'bayaran diterima',
                                'payment received'
                            )}
                        </p>

                        <p>
                            {t(
                                'Tarikh akhir bayaran',
                                'Payment deadline'
                            )}
                            {': '}
                            {payment.payment_deadline ||
                                t(
                                    'Belum dinyatakan',
                                    'Not specified'
                                )}
                        </p>

                        {payment.payment_status ===
                            'overdue' && (
                            <p className="alert">
                                {t(
                                    'Tarikh akhir bayaran telah berlalu dan masih terdapat baki belum dibayar.',
                                    'The payment deadline has passed and an outstanding balance remains.'
                                )}
                            </p>
                        )}

                        {payment.outstanding_amount != null &&
                            Number(
                                payment.outstanding_amount
                            ) < 0 && (
                            <p>
                                {t(
                                    'Lebihan bayaran',
                                    'Overpayment'
                                )}
                                {': '}
                                {formatMoney(
                                    String(Math.abs(
                                        Number(
                                            payment.outstanding_amount
                                        )
                                    ))
                                )}
                            </p>
                        )}
                    </Card>

                    <Card>
                        <h2>
                            {t(
                                'Rekod bayaran baharu',
                                'Record new payment'
                            )}
                        </h2>

                        <p className="muted">
                            {t(
                                'Masukkan jumlah bayaran yang baru diterima, bukan jumlah keseluruhan.',
                                'Enter the newly received payment, not the cumulative total.'
                            )}
                        </p>

                        <label>
                            {t(
                                'Bayaran diterima (RM)',
                                'New payment received (RM)'
                            )}

                            <input
                                value={amount}
                                inputMode="decimal"
                                placeholder="0.00"
                                disabled={
                                    a.busy || needsRefresh
                                }
                                onChange={e => {
                                    A(e.target.value);
                                    C(false);
                                    Saved(false);
                                }}
                            />
                        </label>

                        <label>
                            {t(
                                'Catatan (pilihan)',
                                'Note (optional)'
                            )}

                            <textarea
                                value={note}
                                maxLength={500}
                                disabled={
                                    a.busy || needsRefresh
                                }
                                placeholder={t(
                                    'Contoh: Bayaran melalui pindahan bank',
                                    'Example: Payment via bank transfer'
                                )}
                                onChange={e => {
                                    N(e.target.value);
                                    C(false);
                                    Saved(false);
                                }}
                            />

                            <small className="muted">
                                {note.length} / 500
                            </small>
                        </label>

                        <label className="check">
                            <input
                                type="checkbox"
                                checked={checked}
                                disabled={
                                    a.busy || needsRefresh
                                }
                                onChange={e =>
                                    C(e.target.checked)
                                }
                            />

                            {t(
                                'Saya mengesahkan bahawa bayaran ini telah diterima.',
                                'I confirm that this payment has been received.'
                            )}
                        </label>

                        <button
                            disabled={
                                !checked ||
                                !amount.trim() ||
                                a.busy ||
                                needsRefresh
                            }
                            onClick={() => {
                                if (submitting.current) {
                                    return;
                                }

                                a.run(async () => {
                                    const value = cents(
                                        amount.trim()
                                    );

                                    if (value <= 0) {
                                        throw Error(
                                            t(
                                                'Jumlah bayaran mesti melebihi sifar.',
                                                'Payment must be greater than zero.'
                                            )
                                        );
                                    }

                                    submitting.current = true;
                                    Saved(false);

                                    try {
                                        P(
                                            await api.payment(
                                                id,
                                                amount,
                                                note
                                            )
                                        );

                                        A('');
                                        N('');
                                        C(false);
                                        Saved(true);
                                    } catch (error) {
                                        Refresh(true);
                                        C(false);
                                        throw error;
                                    } finally {
                                        submitting.current = false;
                                    }
                                });
                            }}
                        >
                            {a.busy
                                ? t(
                                    'Sedang merekod...',
                                    'Recording...'
                                )
                                : t(
                                    'Rekod bayaran',
                                    'Record payment'
                                )}
                        </button>

                        {saved && (
                            <p role="status">
                                {t(
                                    'Bayaran berjaya direkodkan.',
                                    'Payment recorded successfully.'
                                )}
                            </p>
                        )}

                        {needsRefresh && (
                            <p className="alert">
                                {t(
                                    'Muat semula rekod dan semak baki sebelum mencuba lagi untuk mengelakkan rekod berganda.',
                                    'Refresh and check the balance before retrying to avoid duplicate payment records.'
                                )}
                            </p>
                        )}
                    </Card>
                </>
            )}

            <Feedback a={a} />
        </>
    );
}
