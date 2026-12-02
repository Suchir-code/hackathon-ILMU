import { diff, type Version, type Comparison } from '../model';
import { useUI } from '../context/AppContext';

export function AgreementComparison({
  base,
  comparison,
}: {
  base: Version;
  comparison: Comparison;
}) {
  const { t, label } = useUI();

  return (
    <>
      {diff(base.terms, comparison.proposed_terms).map(k => (
        <div key={k}>
          <h3>
            {label(k)}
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
                {base.terms[k] || '—'}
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
                {comparison.proposed_terms[k] || '—'}
              </p>
            </div>
          </div>
        </div>
      ))}
    </>
  );
}
