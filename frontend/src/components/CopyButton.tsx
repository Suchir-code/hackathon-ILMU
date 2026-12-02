import { useState } from 'react';
import { useAction } from '../hooks/useAction';
import { Feedback } from './Feedback';

export function Copy({ value }: { value: string }) {
  const a = useAction();
  const [ok, S] = useState(false);
  return <>
    <button className="secondary" onClick={() => a.run(async () => {
      await navigator.clipboard.writeText(value);
      S(true)
    })}>
      {ok ? 'Copied' : 'Copy / Salin'}
    </button>
    <Feedback a={a} />
  </>
}
