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

export function PaymentDashboard() {
  const { id, record, S, a } = useAgreement();
  const [amount, A] = useState(''), [checked, C] = useState(false);
  const v = record?.versions.find(v => v.id === record.latest_confirmed_version_id);
  return <>
    <h1>Payment tracking</h1>
    <Card>
      {v && record ? <>
        <h2>RM {money(Math.max(0, cents(v.terms.payment_amount || '0') - cents(record.received_amount)))}</h2>
        <p>Outstanding · received RM {record.received_amount}</p>
        <label>Total received (RM)<input value={amount} onChange={e => {
          A(e.target.value);
          C(false)
        }} /></label>
        <label className="check"><input type="checkbox" checked={checked} onChange={e => C(e.target.checked)} />I confirm funds have been received.</label>
        <button disabled={!checked || a.busy} onClick={() => a.run(async () => {
          S(await api.payment(id, amount));
          C(false)
        })}>Record payment</button>
      </> : <p>Confirm agreement first.</p>}
      <Feedback a={a} />
    </Card>
  </>
}
