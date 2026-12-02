
import type { useAction } from '../hooks/useAction';
import { LoadingSpinner } from './LoadingSpinner';
import { ErrorMessage } from './ErrorMessage';

export function Feedback({
  a,
}: {
  a: ReturnType<typeof useAction>;
}) {
  return (
    <>
      {a.busy && <LoadingSpinner />}
      {a.error && <ErrorMessage message={a.error} />}
    </>
  );
}
