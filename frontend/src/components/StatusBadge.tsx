import { useUI } from '../context/AppContext';
import type {
    Status,
    PaymentStatus
} from '../model';

export function StatusBadge({
    status
}: {
    status: string;
}) {
    const { t } = useUI();

    const statusLabels: Record<
        Status | PaymentStatus,
        string
    > = {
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

        paid: t(
            'Dibayar sepenuhnya',
            'Paid'
        ),

        partially_paid: t(
            'Dibayar sebahagian',
            'Partially paid'
        ),

        overdue: t(
            'Lewat bayar',
            'Overdue'
        ),

        pending: t(
            'Menunggu bayaran',
            'Pending payment'
        )
    };

    const paymentColors: Record<string, string> = {
        paid: '#15803d',
        partially_paid: '#a16207',
        overdue: '#b91c1c',
        pending: '#475569'
    };

    return (
        <span
            className="pill"
            style={
                paymentColors[status]
                    ? {
                        color: paymentColors[status],
                        borderColor: paymentColors[status]
                    }
                    : undefined
            }
        >
            {statusLabels[
                status as Status | PaymentStatus
            ] || status.replaceAll('_', ' ')}
        </span>
    );
}
