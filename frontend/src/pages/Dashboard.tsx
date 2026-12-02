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

export function Dashboard() {
  const [items, S] = useState<Agreement[]>([]);
  const a = useAction();
  const { t } = useUI();
  useEffect(() => {
    a.run(async () => S(await api.list()))
  }, []);
  return <>
    <div className="hero">
      <div>
        <span className="eyebrow">RUANG PEKERJA</span>
        <h1>
          {t('Kerja dengan yakin.', 'Work with confidence.')}
        </h1>
        <p>
          {t('Semak tawaran sebelum bersetuju.', 'Review offers before agreeing.')}
        </p>
        <Link className="button" to="/jobs/new">+ {t('Semak tawaran', 'New job offer')}</Link>
      </div>
      <Card>
        <small>AGREEMENTS</small>
        <h1>
          {items.length}
        </h1>
        <p>Saved records</p>
      </Card>
    </div>
    <h2>
      {t('Persetujuan saya', 'My agreements')}
    </h2>
    <Feedback a={a} />
    {!items.length && !a.busy && <Card>No agreements yet.</Card>}
    <div className="grid">
      {items.map(x => <JobCard key={x.id} x={x} />)}
    </div>
  </>
}
