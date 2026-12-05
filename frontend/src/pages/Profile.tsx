
import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api, demo } from '../api';
import type {
    UserProfile,
    WorkerType,
    WorkRegion,
    ServiceCategory
} from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';

export function Profile() {
    const { t, lang, setLang } = useUI();
    const a = useAction();

    const [profile, P] =
        useState<UserProfile | null>(null);

    const [saved, S] = useState(false);

    useEffect(() => {
        a.run(async () => {
            P(await api.getProfile());
        });
    }, []);

    function update<K extends keyof UserProfile>(
        key: K,
        value: UserProfile[K]
    ) {
        P(previous => previous
            ? {
                ...previous,
                [key]: value
            }
            : previous
        );

        S(false);
    }

    const categories: {
        value: ServiceCategory;
        label: string;
    }[] = [
        {
            value: 'acting',
            label: t('Lakonan', 'Acting')
        },
        {
            value: 'film_production',
            label: t(
                'Penerbitan filem',
                'Film production'
            )
        },
        {
            value: 'music',
            label: t('Muzik', 'Music')
        },
        {
            value: 'aesthetic',
            label: t(
                'Perkhidmatan estetik',
                'Aesthetic services'
            )
        },
        {
            value: 'translation',
            label: t(
                'Terjemahan',
                'Translation'
            )
        },
        {
            value: 'journalism',
            label: t(
                'Kewartawanan',
                'Journalism'
            )
        },
        {
            value: 'prenatal_postnatal_care',
            label: t(
                'Penjagaan sebelum dan selepas bersalin',
                'Prenatal and postnatal care'
            )
        },
        {
            value: 'elderly_palliative_rehab_care',
            label: t(
                'Penjagaan warga emas, paliatif dan pemulihan',
                'Elderly, palliative and rehabilitation care'
            )
        },
        {
            value: 'photography_videography',
            label: t(
                'Fotografi dan videografi',
                'Photography and videography'
            )
        },
        {
            value: 'other',
            label: t('Lain-lain', 'Other')
        }
    ];

    const booleanValue = (
        value?: boolean | null
    ) => value == null
        ? ''
        : String(value);

    const parseBoolean = (
        value: string
    ): boolean | null =>
        value === ''
            ? null
            : value === 'true';

    const unanswered = t(
        'Belum dinyatakan',
        'Not specified'
    );

    return (
        <>
            <h1>
                {t(
                    'Profil saya',
                    'My profile'
                )}
            </h1>

            <p className="muted">
                {t(
                    'Maklumat profil membantu kami memaparkan sumber dan perlindungan pekerja yang berkaitan dengan situasi anda.',
                    'Your profile helps us display worker resources and protections relevant to your circumstances.'
                )}
            </p>

            {!profile && !a.busy && (
                <button
                    className="secondary"
                    onClick={() =>
                        a.run(async () => {
                            P(await api.getProfile());
                        })
                    }
                >
                    {t(
                        'Cuba lagi',
                        'Try again'
                    )}
                </button>
            )}

            {profile && (
                <>
                    <Card>
                        <h2>
                            {t(
                                'Maklumat peribadi',
                                'Personal information'
                            )}
                        </h2>

                        <label>
                            {t(
                                'Nama paparan',
                                'Display name'
                            )}

                            <input
                                value={
                                    profile.display_name ?? ''
                                }
                                maxLength={100}
                                disabled={a.busy}
                                placeholder={t(
                                    'Nama anda',
                                    'Your name'
                                )}
                                onChange={e =>
                                    update(
                                        'display_name',
                                        e.target.value
                                    )
                                }
                            />
                        </label>

                        <label>
                            {t(
                                'Bahasa pilihan',
                                'Preferred language'
                            )}

                            <select
                                value={
                                    profile.preferred_language ??
                                    lang
                                }
                                disabled={a.busy}
                                onChange={e =>
                                    update(
                                        'preferred_language',
                                        e.target.value as
                                            'ms' | 'en'
                                    )
                                }
                            >
                                <option value="ms">
                                    Bahasa Melayu
                                </option>

                                <option value="en">
                                    English
                                </option>
                            </select>
                        </label>

                        <label>
                            {t(
                                'Nombor WhatsApp (pilihan)',
                                'WhatsApp number (optional)'
                            )}

                            <input
                                type="tel"
                                value={
                                    profile.whatsapp_phone ?? ''
                                }
                                disabled={a.busy}
                                placeholder="+60 12 345 6789"
                                onChange={e =>
                                    update(
                                        'whatsapp_phone',
                                        e.target.value
                                    )
                                }
                            />

                            <small className="muted">
                                {t(
                                    'Digunakan untuk menghubungkan mesej WhatsApp dengan akaun anda.',
                                    'Used to associate WhatsApp messages with your account.'
                                )}
                            </small>
                        </label>
                    </Card>

                    <Card>
                        <h2>
                            {t(
                                'Maklumat pekerjaan',
                                'Employment information'
                            )}
                        </h2>

                        <label>
                            {t(
                                'Adakah anda warganegara Malaysia atau pemastautin tetap?',
                                'Are you a Malaysian citizen or permanent resident?'
                            )}

                            <select
                                value={booleanValue(
                                    profile.is_citizen_pr
                                )}
                                disabled={a.busy}
                                onChange={e =>
                                    update(
                                        'is_citizen_pr',
                                        parseBoolean(
                                            e.target.value
                                        )
                                    )
                                }
                            >
                                <option value="">
                                    {unanswered}
                                </option>

                                <option value="true">
                                    {t('Ya', 'Yes')}
                                </option>

                                <option value="false">
                                    {t('Tidak', 'No')}
                                </option>
                            </select>
                        </label>

                        <label>
                            {t(
                                'Jenis pekerja',
                                'Worker type'
                            )}

                            <select
                                value={
                                    profile.worker_type ?? ''
                                }
                                disabled={a.busy}
                                onChange={e =>
                                    update(
                                        'worker_type',
                                        e.target.value
                                            ? (e.target.value as WorkerType)
                                            : null
                                    )
                                }
                            >
                                <option value="">
                                    {unanswered}
                                </option>

                                <option value="per_job">
                                    {t(
                                        'Pekerja gig / setiap tugasan',
                                        'Gig / per-job worker'
                                    )}
                                </option>

                                <option value="part_time_employee">
                                    {t(
                                        'Pekerja separuh masa',
                                        'Part-time employee'
                                    )}
                                </option>
                            </select>
                        </label>

                        <label>
                            {t(
                                'Adakah anda bekerja melalui platform digital?',
                                'Do you work through a digital platform?'
                            )}

                            <select
                                value={booleanValue(
                                    profile.via_platform
                                )}
                                disabled={a.busy}
                                onChange={e =>
                                    update(
                                        'via_platform',
                                        parseBoolean(
                                            e.target.value
                                        )
                                    )
                                }
                            >
                                <option value="">
                                    {unanswered}
                                </option>

                                <option value="true">
                                    {t('Ya', 'Yes')}
                                </option>

                                <option value="false">
                                    {t('Tidak', 'No')}
                                </option>
                            </select>
                        </label>

                        <label>
                            {t(
                                'Kategori perkhidmatan',
                                'Service category'
                            )}

                            <select
                                value={
                                    profile.service_category ??
                                    ''
                                }
                                disabled={a.busy}
                                onChange={e =>
                                    update(
                                        'service_category',
                                        e.target.value
                                            ? (e.target.value as ServiceCategory)
                                            : null
                                    )
                                }
                            >
                                <option value="">
                                    {unanswered}
                                </option>

                                {categories.map(category => (
                                    <option
                                        key={category.value}
                                        value={category.value}
                                    >
                                        {category.label}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <label>
                            {t(
                                'Wilayah pekerjaan',
                                'Work region'
                            )}

                            <select
                                value={
                                    profile.work_region ?? ''
                                }
                                disabled={a.busy}
                                onChange={e =>
                                    update(
                                        'work_region',
                                        e.target.value
                                            ? (e.target.value as WorkRegion)
                                            : null
                                    )
                                }
                            >
                                <option value="">
                                    {unanswered}
                                </option>

                                <option value="peninsular_labuan">
                                    {t(
                                        'Semenanjung Malaysia / Labuan',
                                        'Peninsular Malaysia / Labuan'
                                    )}
                                </option>

                                <option value="sabah">
                                    Sabah
                                </option>

                                <option value="sarawak">
                                    Sarawak
                                </option>
                            </select>
                        </label>
                    </Card>

                    <Card>
                        <p className="muted">
                            {t(
                                'Maklumat ini digunakan untuk memaparkan panduan yang berkaitan. Ia bukan penentuan kelayakan undang-undang yang muktamad.',
                                'This information is used to display relevant guidance. It is not a definitive determination of legal eligibility.'
                            )}
                        </p>

                        {demo && (
                            <p className="muted">
                                {t(
                                    'Gunakan maklumat rekaan sahaja dalam mod demonstrasi.',
                                    'Use fictional information only in demo mode.'
                                )}
                            </p>
                        )}

                        <button
                            disabled={a.busy}
                            onClick={() =>
                                a.run(async () => {
                                    S(false);

                                    const phone =
                                        profile.whatsapp_phone
                                            ?.trim();

                                    if (
                                        phone &&
                                        !/^(?:\+?60|01)[\d\s-]+$/.test(
                                            phone
                                        )
                                    ) {
                                        throw Error(
                                            t(
                                                'Masukkan nombor telefon Malaysia yang sah.',
                                                'Enter a valid Malaysian phone number.'
                                            )
                                        );
                                    }

                                    const result =
                                        await api.updateProfile({
                                            ...profile,
                                            display_name:
                                                profile.display_name
                                                    ?.trim() ||
                                                null,
                                            preferred_language:
                                                profile.preferred_language ??
                                                (
                                                    lang === 'en'
                                                        ? 'en'
                                                        : 'ms'
                                                ),
                                            whatsapp_phone:
                                                phone || null
                                        });

                                    P(result);

                                    if (
                                        result.preferred_language
                                    ) {
                                        setLang(
                                            result.preferred_language
                                        );
                                    }

                                    S(true);
                                })
                            }
                        >
                            {a.busy
                                ? t(
                                    'Sedang menyimpan...',
                                    'Saving...'
                                )
                                : t(
                                    'Simpan profil',
                                    'Save profile'
                                )}
                        </button>

                        {saved && (
                            <p role="status">
                                {t(
                                    'Profil berjaya disimpan.',
                                    'Profile saved successfully.'
                                )}
                            </p>
                        )}

                        <p>
                            <Link to="/resources">
                                {t(
                                    'Lihat sumber pekerja saya',
                                    'View my worker resources'
                                )} →
                            </Link>
                        </p>
                    </Card>
                </>
            )}

            <Feedback a={a} />
        </>
    );
}
