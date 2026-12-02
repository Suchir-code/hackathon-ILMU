import { Link } from 'react-router-dom';
import { useUI } from '../context/AppContext';
import { Card } from '../components/Card';

export function Landing() {
  const { t } = useUI();

  const features = [
    {
      id: 1,
      title: t(
        '01 · Fahami tawaran kerja',
        '01 · Understand offers'
      ),
      description: t(
        'Ketahui skop kerja, waktu bekerja dan terma bayaran sebelum menerima tawaran.',
        'Know your job scope, working hours and payment terms before accepting.'
      )
    },
    {
      id: 2,
      title: t(
        '02 · Kenal pasti risiko',
        '02 · Identify risks'
      ),
      description: t(
        'Kenal pasti potensi penipuan, terma yang tidak jelas dan maklumat yang tidak lengkap sebelum bersetuju.',
        'Spot potential scams, unclear terms and missing information before committing.'
      )
    },
    {
      id: 3,
      title: t(
        '03 · Jejaki perubahan',
        '03 · Track changes'
      ),
      description: t(
        'Pantau perubahan pada terma yang dipersetujui dan simpan rekod setiap pindaan.',
        'Monitor changes to your agreed terms and keep a record of every revision.'
      )
    }
  ];

  return (
    <>
      <div className="hero">
        <div>
          <span className="eyebrow">
            {t(
              'MALAYSIA · PERLINDUNGAN PEKERJA',
              'MALAYSIA · WORKER PROTECTION'
            )}
          </span>

          <h1>
            {t(
              'Janji jelas. Kerja lebih yakin.',
              'Clear promises. Confident work.'
            )}
          </h1>

          <p>
            {t(
              'Semak tawaran, fahami risiko dan simpan persetujuan kerja anda.',
              'Understand offers, identify risks and keep your agreements.'
            )}
          </p>

          <Link className="button" to="/login">
            {t('Mula sekarang', 'Get started')} →
          </Link>
        </div>

        <Card>
          <small>
            {t('CONTOH', 'EXAMPLE')}
          </small>

          <h2>
            {t('Persediaan acara', 'Event setup')}
          </h2>

          <h1>RM150</h1>

          <p>
            {t(
              '6 jam · Bayaran pada hari yang sama',
              '6 hours · Same-day payment'
            )}
          </p>

          <span className="pill">
            {t(
              'Terma telah disemak',
              'Reviewed terms'
            )}
          </span>
        </Card>
      </div>

      <div className="grid three">
        {features.map(feature => (
          <Card key={feature.id}>
            <h3>{feature.title}</h3>
            <p>{feature.description}</p>
          </Card>
        ))}
      </div>
    </>
  );
}
