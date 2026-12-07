import type { Risk } from '../model';
import { Card } from './Card';
import { useUI } from '../context/AppContext';

export function ScamWarning({ risk }: { risk: Risk }) {
    const { t, translate } = useUI();

    const statusLabels: Record<
        Risk['assessment_status'],
        string
    > = {
        warning_signs_detected: t(
            'Tanda amaran dikesan',
            'Warning signs detected'
        ),

        more_information_required: t(
            'Maklumat lanjut diperlukan',
            'More information required'
        ),

        no_warning_signs_identified: t(
            'Tiada tanda amaran dikenal pasti',
            'No warning signs identified'
        )
    };

    return (
        <Card>
            <h3>
                {t(
                    'Penilaian risiko penipuan',
                    'Scam assessment'
                )}
            </h3>

            <span className="pill">
                {statusLabels[risk.assessment_status]}
            </span>

            {risk.explanation && (
                <p>{translate(risk.explanation)}</p>
            )}

            {risk.risk_indicators.map((x, index) => (
                <div key={`${x.label}-${index}`}>
                    <p>
                        <strong>
                            {translate(x.label)}
                        </strong>
                        <br />
                        {translate(x.explanation)}
                    </p>

                    {x.evidence && (
                        <blockquote>
                            <small>
                                {t('Bukti', 'Evidence')}
                            </small>

                            <p>“{x.evidence}”</p>
                        </blockquote>
                    )}
                </div>
            ))}

            <p className="muted">
                {t(
                    'Penilaian ini tidak menjamin bahawa tawaran kerja tersebut adalah sah.',
                    'No assessment guarantees legitimacy.'
                )}
            </p>
        </Card>
    );
}
