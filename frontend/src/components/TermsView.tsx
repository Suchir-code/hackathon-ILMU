import { keys, type Terms } from '../model';
import { useUI } from '../context/AppContext';

export function TermsView({ terms }: { terms: Terms }) {
  const { label, t } = useUI();

  return (
    <dl>
      {keys.map(k => (
        <div key={k}>
          <dt>
            {label(k)}
          </dt>

          <dd>
            {terms[k] || t('Belum dinyatakan', 'Not specified')}
          </dd>
        </div>
      ))}
    </dl>
  );
}
