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

export function AgreementHistory() {
  const { id = '' } = useParams();
  const [vs, V] = useState<Version[]>([]);
  const a = useAction();
  useEffect(() => {
    a.run(async () => V(await api.history(id)))
  }, [id]);
  return <>
    <h1>Agreement history</h1>
    {vs.map(v => <Card key={v.id}>
      <details>
        <summary>Version {v.version_number} · {v.created_at}</summary>
        <TermsView terms={v.terms} />
      </details>
    </Card>)}
    <Feedback a={a} />
  </>
}
