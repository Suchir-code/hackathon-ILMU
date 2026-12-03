import { Link } from 'react-router-dom';
import { useUI } from '../context/AppContext';
import { Card } from '../components/Card';

type IconName =
  | 'shield'
  | 'scan'
  | 'history'
  | 'clock'
  | 'calendar'
  | 'warning'
  | 'message'
  | 'sparkles'
  | 'document'
  | 'check';

function Icon({ name }: { name: IconName }) {
  const paths: Record<IconName, React.ReactNode> = {
    shield: (
      <>
        <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" />
        <path d="m9 12 2 2 4-4" />
      </>
    ),

    scan: (
      <>
        <path d="M4 7V4h3M17 4h3v3M20 17v3h-3M7 20H4v-3" />
        <path d="M8 9h8M8 12h8M8 15h5" />
      </>
    ),

    history: (
      <>
        <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
        <path d="M3 3v5h5M12 7v5l3 2" />
      </>
    ),

    clock: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),

    calendar: (
      <>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M16 3v4M8 3v4M3 10h18M8 15l2 2 5-5" />
      </>
    ),

    warning: (
      <>
        <path d="M10.3 3.9 2.5 18a2 2 0 0 0 1.7 3h15.6a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
        <path d="M12 9v4M12 17h.01" />
      </>
    ),

    message: (
      <>
        <path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5H4l2-4a8.5 8.5 0 1 1 15-4.5Z" />
        <path d="M8 10h8M8 14h5" />
      </>
    ),

    sparkles: (
      <>
        <path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z" />
        <path d="M5 2v4M3 4h4M19 18v4M17 20h4" />
      </>
    ),

    document: (
      <>
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
        <path d="M14 2v6h6M8 15l3 3 5-5" />
      </>
    ),

    check: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="m8 12 3 3 5-6" />
      </>
    ),
  };

  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {paths[name]}
    </svg>
  );
}

export function Landing() {
  const { t, session } = useUI();

  const features: {
    id: string;
    icon: IconName;
    title: string;
    description: string;
  }[] = [
    {
      id: '01',
      icon: 'scan',
      title: t(
        'Fahami tawaran kerja',
        'Understand offers'
      ),
      description: t(
        'Ketahui skop kerja, waktu bekerja dan terma bayaran sebelum menerima tawaran.',
        'Know your job scope, working hours and payment terms before accepting.'
      ),
    },
    {
      id: '02',
      icon: 'shield',
      title: t(
        'Kenal pasti risiko',
        'Identify risks'
      ),
      description: t(
        'Kenal pasti potensi penipuan, terma yang tidak jelas dan maklumat yang tidak lengkap sebelum bersetuju.',
        'Spot potential scams, unclear terms and missing information before committing.'
      ),
    },
    {
      id: '03',
      icon: 'history',
      title: t(
        'Jejaki perubahan',
        'Track changes'
      ),
      description: t(
        'Pantau perubahan pada terma yang dipersetujui dan simpan rekod setiap pindaan.',
        'Monitor changes to your agreed terms and keep a record of every revision.'
      ),
    },
  ];

  const steps: {
    id: number;
    icon: IconName;
    title: string;
    description: string;
  }[] = [
    {
      id: 1,
      icon: 'message',
      title: t(
        'Hantar tawaran',
        'Submit your offer'
      ),
      description: t(
        'Tampal mesej atau muat naik tangkapan skrin tawaran kerja anda.',
        'Paste a message or upload a screenshot of your job offer.'
      ),
    },
    {
      id: 2,
      icon: 'sparkles',
      title: t(
        'Semak analisis AI',
        'Review AI analysis'
      ),
      description: t(
        'Semak terma, maklumat yang tidak lengkap dan tanda amaran.',
        'Review terms, missing information and potential warning signs.'
      ),
    },
    {
      id: 3,
      icon: 'document',
      title: t(
        'Simpan persetujuan',
        'Save your agreement'
      ),
      description: t(
        'Sahkan terma bersama majikan dan simpan rekod persetujuan anda.',
        'Confirm terms with your employer and keep a record of your agreement.'
      ),
    },
  ];

  const startPath = session ? '/jobs/new' : '/login';

  return (
    <div className="landing-page">

      {/* Hero section */}

      <section className="hero landing-hero">
        <div className="landing-hero-content">

          <div className="hero-tag">
            <Icon name="sparkles" />
            {t(
              'Perlindungan pekerja berkuasa AI',
              'AI-powered worker protection'
            )}
          </div>

          <h1>
            {t('Janji jelas.', 'Clear promises.')}

            <span className="hero-highlight">
              {t(
                'Kerja lebih yakin.',
                'Confident work.'
              )}
            </span>
          </h1>

          <p className="hero-description">
            {t(
              'Fahami tawaran kerja, kenal pasti risiko dan simpan persetujuan anda sebelum mula bekerja.',
              'Understand job offers, identify risks and keep a record of your agreements before starting work.'
            )}
          </p>

          <div className="hero-actions">
            <Link
              className="button hero-primary"
              to={startPath}
            >
              {t(
                'Semak tawaran kerja',
                'Review job offer'
              )} →
            </Link>

            <a
              className="hero-secondary"
              href="#how-it-works"
            >
              {t(
                'Cara berfungsi',
                'How it works'
              )}
            </a>
          </div>

          <div className="hero-support">
            <Icon name="check" />

            <span>
              {t(
                'Direka untuk pekerja di Malaysia',
                'Designed for workers in Malaysia'
              )}
            </span>
          </div>
        </div>

        {/* Sample agreement preview */}

        <div className="offer-preview">

          <div className="offer-preview-header">
            <div className="offer-preview-title">
              <Icon name="document" />

              <strong>
                {t(
                  'Ringkasan tawaran',
                  'Offer summary'
                )}
              </strong>
            </div>

            <span className="example-label">
              {t('CONTOH', 'EXAMPLE')}
            </span>
          </div>

          <div className="offer-preview-body">

            <p className="offer-job-title">
              {t('Persediaan acara', 'Event setup')}
            </p>

            <small>
              {t(
                'Jumlah upah dipersetujui',
                'Agreed payment'
              )}
            </small>

            <div className="offer-amount">
              RM150<span>.00</span>
            </div>

            <div className="offer-metrics">

              <div className="offer-metric">
                <Icon name="clock" />

                <small>
                  {t('Tempoh kerja', 'Working hours')}
                </small>

                <strong>
                  {t('6 jam', '6 hours')}
                </strong>
              </div>

              <div className="offer-metric">
                <Icon name="calendar" />

                <small>
                  {t('Bayaran', 'Payment')}
                </small>

                <strong>
                  {t('Hari yang sama', 'Same day')}
                </strong>
              </div>

            </div>

            <div className="offer-warning">
              <Icon name="warning" />

              <div>
                <strong>
                  {t(
                    'Maklumat lanjut diperlukan',
                    'More information required'
                  )}
                </strong>

                <p>
                  {t(
                    'Identiti majikan belum disahkan.',
                    'Employer identity has not been verified.'
                  )}
                </p>
              </div>
            </div>

            <div className="offer-reviewed">
              <Icon name="check" />

              {t(
                'Contoh hasil semakan terma',
                'Example of reviewed terms'
              )}
            </div>

          </div>
        </div>
      </section>

      {/* Feature section */}

      <section className="landing-section">

        <div className="section-heading">

          <span className="section-eyebrow">
            {t(
              'PERLINDUNGAN PEKERJA',
              'WORKER PROTECTION'
            )}
          </span>

          <h2>
            {t(
              'Bekerja dengan lebih yakin',
              'Work with greater confidence'
            )}
          </h2>

          <p>
            {t(
              'Daripada tawaran pertama hingga bayaran diterima.',
              'From your first job offer to your final payment.'
            )}
          </p>

        </div>

        <div className="grid three landing-features">

          {features.map(feature => (
            <Card key={feature.id}>

              <div className="feature-top">
                <div className="feature-icon">
                  <Icon name={feature.icon} />
                </div>

                <span className="feature-number">
                  {feature.id}
                </span>
              </div>

              <h3>{feature.title}</h3>

              <p>{feature.description}</p>

            </Card>
          ))}

        </div>
      </section>

      {/* How it works section */}

      <section
        id="how-it-works"
        className="how-it-works"
      >

        <div className="section-heading">

          <span className="section-eyebrow">
            {t(
              'MUDAH DAN RINGKAS',
              'SIMPLE AND EASY'
            )}
          </span>

          <h2>
            {t(
              'Bagaimana Dah Janji berfungsi?',
              'How does Dah Janji work?'
            )}
          </h2>

          <p>
            {t(
              'Tiga langkah untuk memahami dan menyimpan persetujuan kerja anda.',
              'Three steps to understand and keep your work agreements.'
            )}
          </p>

        </div>

        <div className="workflow-grid">

          {steps.map(step => (
            <div
              className="workflow-step"
              key={step.id}
            >

              <div className="workflow-icon">
                <Icon name={step.icon} />

                <span className="workflow-number">
                  {step.id}
                </span>
              </div>

              <h3>{step.title}</h3>

              <p>{step.description}</p>

            </div>
          ))}

        </div>

      </section>

      {/* Final call to action */}

      <section className="landing-cta">

        <div>
          <h2>
            {t(
              'Janji yang jelas bermula di sini.',
              'Clear promises start here.'
            )}
          </h2>

          <p>
            {t(
              'Semak tawaran anda sebelum bersetuju untuk bekerja.',
              'Review your offer before agreeing to work.'
            )}
          </p>
        </div>

        <Link className="button" to={startPath}>
          {t(
            'Semak tawaran sekarang',
            'Review your offer now'
          )} →
        </Link>

      </section>

    </div>
  );
}
