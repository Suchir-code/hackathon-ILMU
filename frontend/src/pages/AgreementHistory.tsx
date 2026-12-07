
import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../api';
import type { VersionHistory } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { TermsView } from '../components/TermsView';

export function AgreementHistory() {
    const { id = '' } = useParams();

    const [vs, V] =
        useState<VersionHistory[]>([]);

    const a = useAction();
    const { t } = useUI();

    useEffect(() => {
        V([]);

        a.run(async () =>
            V(await api.history(id))
        );
    }, [id]);

    const sorted = [...vs].sort(
        (a, b) =>
            b.version_number - a.version_number
    );

    return (
        <>
            <h1>
                {t(
                    'Sejarah persetujuan',
                    'Agreement history'
                )}
            </h1>

            <button
                className="secondary"
                disabled={a.busy}
                onClick={() =>
                    a.run(async () =>
                        V(await api.history(id))
                    )
                }
            >
                {t('Muat semula', 'Refresh')}
            </button>

            {sorted.map(v => (
                <Card key={v.id}>
                    <details>
                        <summary>
                            {t('Versi', 'Version')}{' '}
                            {v.version_number}
                            {' · '}

                            <span className="pill">
                                {v.is_locked
                                    ? t(
                                        'Disahkan',
                                        'Confirmed'
                                    )
                                    : t(
                                        'Belum disahkan',
                                        'Not confirmed'
                                    )}
                            </span>
                        </summary>

                        <p className="muted">
                            {new Date(
                                v.created_at
                            ).toLocaleString()}
                        </p>

                        {v.terms ? (
                            <TermsView terms={v.terms} />
                        ) : (
                            <p className="muted">
                                {t(
                                    'Butiran penuh versi ini tidak tersedia melalui API semasa.',
                                    'Full details of this version are unavailable through the current API.'
                                )}
                            </p>
                        )}
                    </details>
                </Card>
            ))}

            <Feedback a={a} />
        </>
    );
}