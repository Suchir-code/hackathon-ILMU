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

export function Login({ initialRegister = false }: { initialRegister?: boolean }) {
  const { setSession, t } = useUI();
  const [email, E] = useState(''), [password, P] = useState(''), [register, R] = useState(initialRegister), [notice, N] = useState('');
  const a = useAction(), nav = useNavigate();
  return <div className="narrow">
    <Card>
      <h1>
        {register ? t('Daftar', 'Register') : t('Log masuk', 'Sign in')}
      </h1>
      {demo ? <>
        <p>Demo session — no real account or security.</p>
        <button onClick={() => {
          setSession(true);
          nav('/dashboard')
        }}>Enter demo</button>
      </> : <form onSubmit={e => {
        e.preventDefault();
        a.run(async () => {
          if (!auth) throw Error('Supabase configuration missing');
          const result = register ? await auth.auth.signUp({ email, password }) : await auth.auth.signInWithPassword({ email, password });
          if (result.error) throw result.error;
          if (result.data.session) {
            setSession(true);
            nav('/dashboard')
          } else N('Check your email to confirm registration.');
        })
      }}>
        <label>Email<input type="email" required value={email} onChange={e => E(e.target.value)} /></label>
        <label>Password<input type="password" minLength={6} required value={password} onChange={e => P(e.target.value)} /></label>
        <button disabled={a.busy}>Continue</button>
        <button type="button" className="secondary" onClick={() => R(!register)}>
          {register ? 'Sign in' : 'Create account'}
        </button>
      </form>}
      <p>
        {notice}
      </p>
      <Feedback a={a} />
    </Card>
  </div>
}
