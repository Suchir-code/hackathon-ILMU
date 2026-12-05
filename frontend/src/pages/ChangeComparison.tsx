
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import {
    updateSample,
    type Comparison
} from '../model';
import { useUI } from '../context/AppContext';
import { useAgreement } from '../hooks/useAgreement';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import {
    AgreementComparison
} from '../components/AgreementComparison';

export function ChangeComparison() {
    const { id, record, a } = useAgreement();
    const { t } = useUI();

    const [text, T] = useState('');
    const [comparison, C] =
        useState<Comparison | null>(null);
    const [approved, A] = useState(false);

    const nav = useNavigate();

    const hasConfirmedVersion =
        !!record?.latest_confirmed_version_id;

    if (!record) {
        return <Feedback a={a} />;
    }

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
                {!hasConfirmedVersion ? (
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
                                maxLength={10000}
                                disabled={
                                    a.busy ||
                                    !!comparison?.change_id
                                }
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

                            <small className="muted">
                                {text.length} / 10,000
                            </small>
                        </label>

                        <button
                            className="secondary"
                            disabled={
                                a.busy ||
                                !!comparison?.change_id
                            }
                            onClick={() => {
                                T(updateSample);
                                C(null);
                                A(false);
                            }}
                        >
                            {t(
                                'Gunakan contoh',
                                'Use example'
                            )}
                        </button>

                        <button
                            disabled={
                                !text.trim() ||
                                text.length > 10000 ||
                                a.busy ||
                                !!comparison?.change_id
                            }
                            onClick={() =>
                                a.run(async () => {
                                    C(
                                        await api.compare(
                                            id,
                                            text
                                        )
                                    );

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

            {comparison && (
                <Card>
                    <h2>
                        {comparison.changes.length}{' '}
                        {t(
                            'perubahan yang dicadangkan',
                            'proposed changes'
                        )}
                    </h2>

                    {!comparison.changes.length ? (
                        <p>
                            {t(
                                'Tiada perubahan pada terma yang dipersetujui.',
                                'No changes to the agreed terms were found.'
                            )}
                        </p>
                    ) : (
                        <>
                            <AgreementComparison
                                comparison={comparison}
                            />

                            <label className="check">
                                <input
                                    type="checkbox"
                                    checked={approved}
                                    disabled={a.busy}
                                    onChange={e =>
                                        A(e.target.checked)
                                    }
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
                                    !comparison.change_id
                                }
                                onClick={() =>
                                    a.run(async () => {
                                        await api.revise(
                                            id,
                                            comparison,
                                            'accept'
                                        );

                                        nav(
                                            `/agreements/${id}`
                                        );
                                    })
                                }
                            >
                                {t(
                                    'Terima perubahan',
                                    'Accept changes'
                                )}
                            </button>

                            <button
                                className="secondary"
                                disabled={
                                    !approved ||
                                    a.busy ||
                                    !comparison.change_id
                                }
                                onClick={() =>
                                    a.run(async () => {
                                        await api.revise(
                                            id,
                                            comparison,
                                            'reject'
                                        );

                                        nav(
                                            `/agreements/${id}`
                                        );
                                    })
                                }
                            >
                                {t(
                                    'Tolak perubahan',
                                    'Reject changes'
                                )}
                            </button>

                            <p className="muted">
                                {t(
                                    'Perubahan yang diterima memerlukan pengesahan semula. Versi asal yang telah disahkan kekal tanpa perubahan.',
                                    'Accepted changes require renewed confirmation. The original confirmed version remains unchanged.'
                                )}
                            </p>
                        </>
                    )}
                </Card>
            )}

            <Feedback a={a} />
        </>
    );
}