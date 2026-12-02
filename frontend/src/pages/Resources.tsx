import { Card } from '../components/Card';
import { useUI } from '../context/AppContext';

export function Resources() {
  const { t } = useUI();

  return (
    <Card>
      <h1>
        {t(
          'Sumber untuk pekerja',
          'Worker resources'
        )}
      </h1>

      <p>
        {t(
          'Pautan rasmi akan ditambah selepas disahkan oleh pasukan kami. Tiada nasihat undang-undang peribadi diberikan.',
          'Official links will be added after team verification. No personalised legal advice.'
        )}
      </p>
    </Card>
  );
}
