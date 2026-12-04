import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import type { Agreement } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { JobCard } from '../components/JobCard';

export function Dashboard() {
  const [items, S] = useState<Agreement[]>([]);
  const a = useAction();
  const { t } = useUI();

  useEffect(() => {
    a.run(async () => S(await api.list()));
  }, []);

  return (
    <>
      <div className="hero">
        <div>
          <span className="eyebrow">
            {t('RUANG PEKERJA', 'WORKER SPACE')}
          </span>

          <h1>
            {t(
              'Kerja dengan yakin.',
              'Work with confidence.'
            )}
          </h1>

          <p>
            {t(
              'Semak tawaran sebelum bersetuju.',
              'Review offers before agreeing.'
            )}
          </p>

          <Link className="button" to="/jobs/new">
            + {t('Semak tawaran', 'New job offer')}
          </Link>
        </div>

        <Card>
          <small>
            {t('PERSETUJUAN', 'AGREEMENTS')}
          </small>

          <h1>{items.length}</h1>

          <p>
            {t('Rekod disimpan', 'Saved records')}
          </p>
        </Card>
      </div>

      <div
          style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '12px'
          }}
      >
          <h2>
              {t('Persetujuan saya', 'My agreements')}
          </h2>

          <button
              className="secondary"
              disabled={a.busy}
              onClick={() =>
                  a.run(async () => {
                      S(await api.list());
                  })
              }
          >
              {t('Muat semula', 'Refresh')}
          </button>
      </div>

      <Feedback a={a} />

      {!items.length && !a.busy && (
        <Card>
          {t(
            'Tiada persetujuan lagi.',
            'No agreements yet.'
          )}
        </Card>
      )}

      <div className="grid">
        {items.map(x => (
          <JobCard key={x.id} x={x} />
        ))}
      </div>
    </>
  );
}
