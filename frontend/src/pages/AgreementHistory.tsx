import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../api';
import type { Version } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { TermsView } from '../components/TermsView';

export function AgreementHistory() {
  const { id = '' } = useParams();
  const [vs, V] = useState<Version[]>([]);

  const a = useAction();
  const { t } = useUI();

  useEffect(() => {
    a.run(async () => V(await api.history(id)));
  }, [id]);

  return (
    <>
      <h1>
        {t(
          'Sejarah persetujuan',
          'Agreement history'
        )}
      </h1>

      {vs.map(v => (
        <Card key={v.id}>
          <details>
            <summary>
              {t('Versi', 'Version')} {v.version_number}
              {' · '}
              {v.created_at}
            </summary>

            <TermsView terms={v.terms} />
          </details>
        </Card>
      ))}

      <Feedback a={a} />
    </>
  );
}
