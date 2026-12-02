import type { Risk } from '../model';
import { Card } from './Card';
export function ScamWarning({ risk }: { risk: Risk }) { return <Card>
          <h3>Scam assessment</h3>
          <span className="pill">
            {risk.assessment_status.replaceAll('_', ' ')}
          </span>
          <p>
            {risk.explanation}
          </p>
          {risk.risk_indicators.map(x => <p key={x.label}>
            <strong>
              {x.label}
            </strong>
            <br />
            {x.explanation}
          </p>)}
          <p className="muted">No assessment guarantees legitimacy.</p>
        </Card>; }
