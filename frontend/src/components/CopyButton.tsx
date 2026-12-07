import { useState } from 'react';
import { useAction } from '../hooks/useAction';
import { Feedback } from './Feedback';
import { useUI } from '../context/AppContext';

export function Copy({ value }: { value: string }) {
  const a = useAction();
  const [ok, S] = useState(false);
  const { t } = useUI();

  return (
    <>
      <button
        className="secondary"
        onClick={() =>
          a.run(async () => {
            await navigator.clipboard.writeText(value);
            S(true);
          })
        }
      >
        {ok
          ? t('Disalin', 'Copied')
          : t('Salin', 'Copy')}
      </button>

      <Feedback a={a} />
    </>
  );
}
