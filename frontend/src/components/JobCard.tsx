import { Link } from 'react-router-dom';
import type { Agreement } from '../model';
import { Card } from './Card';
import { StatusBadge } from './StatusBadge';
export function JobCard({ x }: { x: Agreement }) { return <Card>
        <StatusBadge status={x.status} />
        <h2>
          {x.versions.at(-1)?.terms.job_title || 'Untitled job'}
        </h2>
        <p>RM {x.versions.at(-1)?.terms.payment_amount || '—'}</p>
        <Link to={`/agreements/${x.id}`}>View agreement →</Link>
      </Card>; }
