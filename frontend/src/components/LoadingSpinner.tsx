
import { useUI } from '../context/AppContext';

export function LoadingSpinner() {
  const { t } = useUI();

  return (
    <p role="status">
      {t(
        'Sedang diproses…',
        'Processing…'
      )}
    </p>
  );
}
