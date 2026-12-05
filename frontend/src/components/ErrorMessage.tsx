import { useUI } from '../context/AppContext';

export function ErrorMessage({
  message,
}: {
  message: string;
}) {
  const { lang } = useUI();

  const translations: Record<string, string> = {
    'Request failed':
      'Permintaan gagal',

    'Agreement not found':
      'Persetujuan tidak dijumpai',

    'Demo only supports the supplied example. Live extraction requires the backend.':
      'Mod demo hanya menyokong contoh yang disediakan. Pengekstrakan sebenar memerlukan sistem backend.',

    'This version is already confirmed.':
      'Versi ini telah disahkan.',

    'Invalid or expired demo link.':
      'Pautan demo tidak sah atau telah tamat tempoh.',

    'Outdated link':
      'Pautan sudah tidak terkini',

    'Confirm an agreement first.':
      'Sahkan persetujuan terlebih dahulu.',

    'Confirm agreement first':
      'Sahkan persetujuan terlebih dahulu.',

    'Demo supports the supplied change example only.':
      'Mod demo hanya menyokong contoh perubahan yang disediakan.',

    'Demo requires RM150 and 6 hours.':
      'Mod demo memerlukan RM150 dan 6 jam.',

    'Confirmed version changed.':
      'Versi yang telah disahkan telah berubah.',

    'Amount exceeds agreed payment':
      'Jumlah melebihi bayaran yang dipersetujui',

    'Enter a valid amount with up to two decimal places.':
      'Masukkan jumlah yang sah dengan maksimum dua tempat perpuluhan.',

    'Amount too large':
      'Jumlah terlalu besar',
  };

  function translateMessage() {
    if (lang !== 'ms') {
      return message;
    }

    const requestError = message.match(
      /^Request failed \((\d+)\)\. Please retry or contact support\.$/
    );

    if (requestError) {
      return `Permintaan gagal (${requestError[1]}). Sila cuba lagi atau hubungi sokongan.`;
    }

    return translations[message] || message;
  }

  return (
    <p role="alert" className="alert">
      {translateMessage()}
    </p>
  );
}
