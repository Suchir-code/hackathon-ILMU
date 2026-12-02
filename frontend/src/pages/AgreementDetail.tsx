import { useState, useEffect } from 'react';
import { Link, useNavigate, useParams, Navigate } from 'react-router-dom';
import { api, auth, demo } from '../api';
import { fields, keys, sample, updateSample, diff, cents, money, type Job, type Agreement, type Comparison, type Version } from '../model';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { useAgreement } from '../hooks/useAgreement';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';
import { TermsView } from '../components/TermsView';
import { Copy } from '../components/CopyButton';
import { JobCard } from '../components/JobCard';
import { ScamWarning } from '../components/ScamWarning';
import { AgreementComparison } from '../components/AgreementComparison';

export function AgreementDetail() {
  const { id, record, S, a } = useAgreement();
  const [link, L] = useState('');
  if (!record) return <Feedback a={a} />;
  const v = record.versions.at(-1)!;
  return <>
    <small>03 / 04</small>
    <h1>
      {v.terms.job_title}
    </h1>
    <span className="pill">
      {record.status.replaceAll('_', ' ')}
    </span>
    <div className="layout">
      <Card>
        <h2>Agreement · v{v.version_number}</h2>
        <TermsView terms={v.terms} />
        <button className="secondary" onClick={() => window.print()}>Print summary</button>
      </Card>
      <div>
        <Card>
          <h3>Employer confirmation</h3>
          <button disabled={a.busy || !['draft', 'revision_pending', 'awaiting_confirmation'].includes(record.status)} onClick={() => a.run(async () => {
            const r = await api.link(id);
            L(`${location.origin}/confirm/${r.token}`);
            S(await api.detail(id))
          })}>Generate confirmation link</button>
          {link && <>
            <input readOnly value={link} />
            <Copy value={link} />
            <Link to={new URL(link).pathname}>Open confirmation page</Link>
            {demo && <p>Demo link works only in this running tab.</p>}
          </>}
          {record.confirmation && <p>{record.confirmation.method} · {record.confirmation.confirmed_at}</p>}
          <p className="muted">Confirmation does not verify identity or guarantee legal enforceability.</p>
        </Card>
        <Card>
          <h3>Monitor agreement</h3>
          <Link className="button" to={`/agreements/${id}/changes`}>Compare new message</Link>
          <Link className="button secondary" to={`/agreements/${id}/history`}>Version history</Link>
          <Link to={`/agreements/${id}/payments`}>Payment tracking</Link>
        </Card>
      </div>
    </div>
    <Feedback a={a} />
  </>
}
