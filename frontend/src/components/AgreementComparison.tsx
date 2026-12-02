import { diff, fields, type Version, type Comparison } from '../model';
export function AgreementComparison({ base, comparison }: { base: Version; comparison: Comparison }) { return <>{diff(base.terms, comparison.proposed_terms).map(k => <div key={k}>
        <h3>
          {fields[k]}
        </h3>
        <div className="grid">
          <div className="old">
            <small>Confirmed original</small>
            <p>
              {base.terms[k] || '—'}
            </p>
          </div>
          <div className="new">
            <small>Proposed change</small>
            <p>
              {comparison.proposed_terms[k] || '—'}
            </p>
          </div>
        </div>
      </div>)}
      </>; }
