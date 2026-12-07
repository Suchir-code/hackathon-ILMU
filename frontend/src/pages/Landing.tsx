import { Link } from 'react-router-dom';
import { useUI } from '../context/AppContext';

export function Landing() {
  const { t, session } = useUI();

  const startPath = session
    ? '/jobs/new'
    : '/login';

  const features = [
    {
      number: '01',
      title: t(
        'Fahami tawaran kerja',
        'Understand your job offer'
      ),
      description: t(
        'Semak upah, waktu bekerja dan tanggungjawab anda sebelum menerima tawaran.',
        'Check your pay, working hours and responsibilities before accepting an offer.'
      ),
    },
    {
      number: '02',
      title: t(
        'Tanya sebelum bersetuju',
        'Ask before agreeing'
      ),
      description: t(
        'Kenal pasti maklumat yang belum jelas dan tanda amaran. Dapatkan penjelasan daripada majikan.',
        'Identify missing information and warning signs. Ask your employer for clarification.'
      ),
    },
    {
      number: '03',
      title: t(
        'Simpan persetujuan anda',
        'Keep a record of your agreement'
      ),
      description: t(
        'Simpan terma yang dipersetujui, jejaki perubahan dan pantau bayaran kerja anda.',
        'Keep your agreed terms, track changes and monitor your payments.'
      ),
    },
  ];

  const steps = [
    {
      number: '1',
      title: t(
        'Masukkan tawaran',
        'Add your job offer'
      ),
      description: t(
        'Tampal mesej, muat naik tangkapan skrin atau rakaman suara.',
        'Paste a message, upload a screenshot or add a voice note.'
      ),
    },
    {
      number: '2',
      title: t(
        'Semak butiran',
        'Review the details'
      ),
      description: t(
        'Semak dan betulkan maklumat yang dikenal pasti oleh ILMU AI.',
        'Review and correct the information extracted by ILMU AI.'
      ),
    },
    {
      number: '3',
      title: t(
        'Sahkan persetujuan',
        'Confirm your agreement'
      ),
      description: t(
        'Kongsi terma dengan majikan dan simpan rekod persetujuan anda.',
        'Share the terms with your employer and keep a record of your agreement.'
      ),
    },
  ];

  return (
    <div className="dj-landing">

      {/* Hero */}

      <section className="dj-hero">

        <div className="dj-hero-copy">

          <p className="dj-kicker">
            {t(
              'Untuk pekerja di Malaysia',
              'For workers in Malaysia'
            )}
          </p>

          <h1>
            {t(
              'Sah dulu,',
              'Know your terms'
            )}

            <span>
              {t(
                'baru kerja.',
                'before you work.'
              )}
            </span>
          </h1>

          <p className="dj-hero-description">
            {t(
              'Pastikan upah, waktu bekerja dan skop kerja jelas sebelum anda bersetuju. Simpan rekod supaya setiap janji tidak dilupakan.',
              'Make sure your pay, working hours and job scope are clear before you agree. Keep a record so every promise is remembered.'
            )}
          </p>

          <div className="dj-hero-actions">

            <Link
              className="button dj-primary"
              to={startPath}
            >
              {t(
                'Semak tawaran kerja',
                'Review a job offer'
              )}

              <span aria-hidden="true">→</span>
            </Link>

            <a
              className="dj-text-link"
              href="#how-it-works"
            >
              {t(
                'Cara penggunaan',
                'How it works'
              )}
            </a>

          </div>

          <p className="dj-input-note">
            {t(
              'Mesej, tangkapan skrin atau rakaman suara.',
              'Messages, screenshots or voice notes.'
            )}
          </p>

        </div>

        {/* Example job offer */}

        <div className="dj-demo">

          <div className="dj-demo-heading">

            <span>
              {t(
                'Contoh tawaran kerja',
                'Example job offer'
              )}
            </span>

            <span className="dj-demo-label">
              WhatsApp
            </span>

          </div>

          <div className="dj-message">

            <p>
              Hi, esok boleh tolong setup event?
              6 jam je, bayar RM150 lepas habis
              kerja.
            </p>

            <small>
              {t(
                '10:32 pagi',
                '10:32 AM'
              )}
            </small>

          </div>

          <div className="dj-demo-transition">

            <span aria-hidden="true">↓</span>

            {t(
              'Butiran yang dikenal pasti',
              'Extracted job details'
            )}

          </div>

          <div className="dj-example-card">

            <p className="dj-example-title">
              {t(
                'Persediaan acara',
                'Event setup'
              )}
            </p>

            <div className="dj-example-amount">
              RM150.00
            </div>

            <dl className="dj-example-details">

              <div>
                <dt>
                  {t(
                    'Waktu bekerja',
                    'Working hours'
                  )}
                </dt>

                <dd>
                  {t('6 jam', '6 hours')}
                </dd>
              </div>

              <div>
                <dt>
                  {t('Bayaran', 'Payment')}
                </dt>

                <dd>
                  {t(
                    'Selepas kerja selesai',
                    'After work is completed'
                  )}
                </dd>
              </div>

            </dl>

            <div className="dj-example-warning">

              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <circle cx="12" cy="12" r="9" />
                <path d="M12 8v4M12 16h.01" />
              </svg>

              <div>
                <strong>
                  {t(
                    'Maklumat belum lengkap',
                    'Missing information'
                  )}
                </strong>

                <p>
                  {t(
                    'Lokasi kerja belum dinyatakan.',
                    'Work location has not been specified.'
                  )}
                </p>
              </div>

            </div>

          </div>

          <p className="dj-demo-caption">
            {t(
              'Contoh ilustrasi, bukan tawaran sebenar.',
              'Illustrative example, not a real job offer.'
            )}
          </p>

        </div>

      </section>

      {/* Product features */}

      <section className="dj-features">

        <div className="dj-section-intro">

          <h2>
            {t(
              'Tawaran jelas. Rekod terjaga.',
              'Clear terms. A record to keep.'
            )}
          </h2>

          <p>
            {t(
              'Daripada tawaran pertama sehingga bayaran diterima.',
              'From your first job offer to your final payment.'
            )}
          </p>

        </div>

        <div className="dj-feature-list">

          {features.map(feature => (

            <article
              className="dj-feature-row"
              key={feature.number}
            >

              <span className="dj-feature-number">
                {feature.number}
              </span>

              <div>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
              </div>

            </article>

          ))}

        </div>

      </section>

      {/* How it works */}

      <section
        id="how-it-works"
        className="dj-workflow"
      >

        <h2>
          {t(
            'Bagaimana ia berfungsi?',
            'How does it work?'
          )}
        </h2>

        <div className="dj-workflow-grid">

          {steps.map(step => (

            <article
              className="dj-workflow-step"
              key={step.number}
            >

              <span className="dj-step-number">
                {step.number}
              </span>

              <h3>{step.title}</h3>

              <p>{step.description}</p>

            </article>

          ))}

        </div>

        <p className="dj-review-note">
          {t(
            'Anda sentiasa menentukan terma akhir. Semak maklumat sebelum berkongsi persetujuan dengan majikan.',
            'You remain in control of the final terms. Review the information before sharing an agreement with your employer.'
          )}
        </p>

      </section>

      {/* Final call to action */}

      <section className="dj-final-cta">

        <div>

          <h2>
            {t(
              'Ada tawaran kerja baharu?',
              'Received a new job offer?'
            )}
          </h2>

          <p>
            {t(
              'Semak dahulu sebelum anda bersetuju.',
              'Review the details before you agree.'
            )}
          </p>

        </div>

        <Link
          className="button dj-primary"
          to={startPath}
        >
          {t(
            'Semak tawaran',
            'Review your offer'
          )}

          <span aria-hidden="true">→</span>
        </Link>

      </section>

    </div>
  );
}
