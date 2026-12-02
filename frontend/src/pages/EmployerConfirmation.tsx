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

export function EmployerConfirmation() {
  const { token = '' } = useParams();
  const [v, V] = useState<Version | null>(null), [comment, C] = useState(''), [done, D] = useState('');
  const a = useAction();
  useEffect(() => {
    a.run(async () => V((await api.publicGet(token)).version))
  }, [token]);
  return <div className="narrow">
    <Card>
      <h1>Review shared agreement</h1>
      {done ? <p role="status">
        {done}
      </p> : v && <>
        <p>Version {v.version_number}</p>
        <TermsView terms={v.terms} />
        <label>Correction request<textarea value={comment} onChange={e => C(e.target.value)} /></label>
        <button disabled={a.busy} onClick={() => a.run(async () => {
          await api.confirm(token, 'acknowledge', '');
          D('Acknowledgement recorded.')
        })}>Acknowledge terms</button>
        <button className="secondary" disabled={a.busy || !comment.trim()} onClick={() => a.run(async () => {
          await api.confirm(token, 'request_correction', comment);
          D('Correction requested.')
        })}>Request correction</button>
      </>}
      <Feedback a={a} />
    </Card>
  </div>
}
