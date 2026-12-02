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

export function ChangeComparison() {
  const { id, record, a } = useAgreement();
  const [text, T] = useState(''), [comparison, C] = useState<Comparison | null>(null), [approved, A] = useState(false);
  const nav = useNavigate();
  const base = record?.versions.find(v => v.id === record.latest_confirmed_version_id);
  return <>
    <small>04 / 04</small>
    <h1>Compare agreement changes</h1>
    <Card>
      {!base ? <p>A confirmed agreement is required.</p> : <>
        <label>New employer message<textarea value={text} onChange={e => {
          T(e.target.value);
          C(null);
          A(false)
        }} /></label>
        <button className="secondary" onClick={() => {
          T(updateSample);
          C(null);
          A(false)
        }}>Use example</button>
        <button disabled={!text.trim() || a.busy} onClick={() => a.run(async () => {
          C(await api.compare(id, text));
          A(false)
        })}>Compare changes</button>
      </>}
    </Card>
    {base && comparison && <Card>
      <h2>{diff(base.terms, comparison.proposed_terms).length} proposed changes</h2>
      <p className="alert">
        {comparison.explanation}
      </p>
      <AgreementComparison base={base} comparison={comparison} />
      <label className="check"><input type="checkbox" checked={approved} onChange={e => A(e.target.checked)} />I reviewed the proposed changes.</label>
      <button disabled={!approved || a.busy || !diff(base.terms, comparison.proposed_terms).length} onClick={() => a.run(async () => {
        await api.revise(id, comparison);
        nav(`/agreements/${id}`)
      })}>Create revision for renewed confirmation</button>
      <p>Original confirmed version remains unchanged.</p>
    </Card>}
    <Feedback a={a} />
  </>
}
