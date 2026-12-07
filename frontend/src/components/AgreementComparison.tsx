import {
    keys,
    type Comparison
} from '../model';
import { useUI } from '../context/AppContext';

export function AgreementComparison({
    comparison
}: {
    comparison: Comparison;
}) {
    const { t, label, lang } = useUI();

    return (
        <>
            {comparison.changes.map((change, index) => {
                const field =
                    change.field === 'additional_terms'
                        ? 'additional_obligations'
                        : change.field;

                const key = keys.find(
                    k => k === field
                );

                return (
                    <div key={`${field}-${index}`}>
                        <h3>
                            {key
                                ? label(key)
                                : field.replaceAll('_', ' ')}
                        </h3>

                        <div className="grid">
                            <div className="old">
                                <small>
                                    {t(
                                        'Terma asal yang disahkan',
                                        'Confirmed original'
                                    )}
                                </small>

                                <p>
                                    {change.old ?? '—'}
                                </p>
                            </div>

                            <div className="new">
                                <small>
                                    {t(
                                        'Perubahan yang dicadangkan',
                                        'Proposed change'
                                    )}
                                </small>

                                <p>
                                    {change.new ?? '—'}
                                </p>
                            </div>
                        </div>

                        <p className="muted">
                            {lang === 'ms'
                                ? change.explanation_bm
                                : change.explanation_en}
                        </p>
                    </div>
                );
            })}
        </>
    );
}
