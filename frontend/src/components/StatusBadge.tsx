import { useUI } from '../context/AppContext';
import type { Status } from '../model';

export function StatusBadge({ status }: { status: string }) {
  const { t } = useUI();

  const statusLabels: Record<Status, string> = {
    draft: t(
      'Draf',
      'Draft'
    ),

    awaiting_confirmation: t(
      'Menunggu pengesahan',
      'Awaiting confirmation'
    ),

    confirmation_recorded: t(
      'Pengesahan direkodkan',
      'Confirmation recorded'
    ),

    acknowledgement_submitted: t(
      'Akuan penerimaan dihantar',
      'Acknowledgement submitted'
    ),

    revision_pending: t(
      'Pindaan belum selesai',
      'Revision pending'
    ),

    cancelled: t(
      'Dibatalkan',
      'Cancelled'
    ),
  };

  return (
    <span className="pill">
      {statusLabels[status as Status] ||
        status.replaceAll('_', ' ')}
    </span>
  );
}
