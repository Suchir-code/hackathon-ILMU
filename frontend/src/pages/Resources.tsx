import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api, demo } from '../api';
import type {
    RightsResponse,
    LegalRouting
} from '../model';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';

export function Resources() {
    const { t, session } = useUI();
    const a = useAction();

    const [data, D] =
        useState<RightsResponse | null>(null);

    async function loadRights() {
        D(await api.getRights(session));
    }

    useEffect(() => {
        D(null);
        a.run(loadRights);
    }, [session]);

    const routingLabels: Record<
        LegalRouting,
        string
    > = {
        gig_workers_act: t(
            'Akta Pekerja Gig 2025 (Akta 872)',
            'Gig Workers Act 2025 (Act 872)'
        ),

        employment_act: t(
            'Akta Kerja 1955',
            'Employment Act 1955'
        ),

        general: t(
            'Panduan umum pekerja',
            'General worker guidance'
        )
    };

    const verifiedRights =
        data?.rights.filter(
            right => right.verified === true
        ) ?? [];

    function safeSource(url: string) {
        try {
            const parsed = new URL(url);

            return parsed.protocol === 'https:'
                ? parsed.href
                : null;
        } catch {
            return null;
        }
    }

    return (
        <>
            <h1>
                {t(
                    'Sumber untuk pekerja',
                    'Worker resources'
                )}
            </h1>

            <p className="muted">
                {t(
                    'Ketahui perlindungan dan sumber rasmi yang berkaitan dengan pekerjaan anda.',
                    'Explore worker protections and official resources relevant to your work.'
                )}
            </p>

            <Card>
                <h2>
                    {t(
                        'Panduan berdasarkan profil',
                        'Profile-based guidance'
                    )}
                </h2>

                <p>
                    {session
                        ? t(
                            'Panduan ini menggunakan maklumat pekerjaan dalam profil anda.',
                            'This guidance uses the employment information saved in your profile.'
                        )
                        : t(
                            'Log masuk dan lengkapkan profil untuk mendapatkan panduan yang lebih berkaitan.',
                            'Sign in and complete your profile for more relevant guidance.'
                        )}
                </p>

                <Link
                    className="button"
                    to={session ? '/profile' : '/login'}
                >
                    {session
                        ? t(
                            'Kemas kini profil',
                            'Update profile'
                        )
                        : t(
                            'Log masuk',
                            'Sign in'
                        )}
                </Link>

                <button
                    className="secondary"
                    disabled={a.busy}
                    onClick={() =>
                        a.run(loadRights)
                    }
                >
                    {t(
                        'Muat semula panduan',
                        'Refresh guidance'
                    )}
                </button>
            </Card>

            {data && (
                <>
                    <Card>
                        <small className="muted">
                            {t(
                                'Panduan yang berkaitan',
                                'Relevant guidance'
                            )}
                        </small>

                        <h2>
                            {routingLabels[data.routing] ||
                                data.routing}
                        </h2>

                        <p>
                            {demo
                                ? t(
                                    'Contoh pengelasan berdasarkan maklumat profil demonstrasi.',
                                    'Example routing based on demo profile information.'
                                )
                                : data.reason}
                        </p>

                        <p className="muted">
                            {t(
                                'Pengelasan ini bukan pengesahan muktamad bahawa sesuatu undang-undang terpakai kepada anda.',
                                'This classification does not definitively establish that a particular law applies to you.'
                            )}
                        </p>
                    </Card>

                    <h2>
                        {t(
                            'Maklumat hak pekerja',
                            'Worker rights information'
                        )}
                    </h2>

                    {verifiedRights.length === 0 ? (
                        <Card>
                            <p>
                                {demo
                                    ? t(
                                        'Mod demonstrasi tidak memaparkan kandungan undang-undang sebenar.',
                                        'Demo mode does not display live legal content.'
                                    )
                                    : t(
                                        'Tiada maklumat hak yang telah disahkan tersedia buat masa ini untuk pengelasan ini.',
                                        'No verified rights information is currently available for this classification.'
                                    )}
                            </p>
                        </Card>
                    ) : (
                        verifiedRights.map(
                            (right, index) => {
                                const source =
                                    safeSource(
                                        right.source_url
                                    );

                                return (
                                    <Card
                                        key={`${right.title}-${index}`}
                                    >
                                        <span className="pill">
                                            {t(
                                                'Sumber disahkan',
                                                'Verified source'
                                            )}
                                        </span>

                                        <small className="muted">
                                            {right.law}
                                        </small>

                                        <h3>
                                            {right.title}
                                        </h3>

                                        <p>
                                            {right.summary}
                                        </p>

                                        {source && (
                                            <a
                                                href={source}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                            >
                                                {right.source_name} ↗
                                            </a>
                                        )}
                                    </Card>
                                );
                            }
                        )
                    )}

                    <Card>
                        <h3>
                            {t(
                                'Penafian',
                                'Disclaimer'
                            )}
                        </h3>

                        <p>
                            {t(
                                'Maklumat ini adalah panduan umum dan bukan nasihat undang-undang peribadi.',
                                'This information is general guidance and not personalised legal advice.'
                            )}
                        </p>

                        {!demo && (
                            <p className="muted">
                                {data.disclaimer}
                            </p>
                        )}
                    </Card>
                </>
            )}

            <Feedback a={a} />
        </>
    );
}
