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

export function JobReview({ job, onJob }: { job: Job | null; onJob: (j: Job) => void }) {
  const [reviewed, R] = useState(false), [message, M] = useState(''), [mode, Mode] = useState('clarification'), [instructions, I] = useState('');
  const a = useAction(), nav = useNavigate(), { label, lang, t } = useUI();
  if (!job) return <Navigate to="/jobs/new" />;
  return <>
    <small>02 / 04</small>
    <h1>
      {t('Semak butiran kerja', 'Review job details')}
    </h1>
    <div className="layout">
      <Card>
        <h2>Extracted terms</h2>
        <div className="grid">
          {keys.map(k => <label key={k}>
            {label(k)}
            {(!job.terms[k] || job.ambiguous_fields.includes(k)) && <span className="missing">
              {job.ambiguous_fields.includes(k) ? 'Ambiguous' : job.missing_fields.includes(k) ? 'Missing' : 'Not provided'}
            </span>}
            <input value={job.terms[k] || ''} onChange={e => {
              onJob({ ...job, terms: { ...job.terms, [k]: e.target.value || null }, ambiguous_fields: job.ambiguous_fields.filter(x => x !== k) });
              R(false)
            }} />
            {job.source_references[k] && <small>Source: “{job.source_references[k]}”</small>}
          </label>)}
        </div>
        <label className="check"><input type="checkbox" checked={reviewed} onChange={e => R(e.target.checked)} />I reviewed and corrected these details.</label>
        <button disabled={!reviewed || a.busy} onClick={() => a.run(async () => {
          if (!job.terms.job_title?.trim()) throw Error('Job title required');
          if (job.terms.payment_amount) cents(job.terms.payment_amount);
          const record = await api.create(job);
          nav(`/agreements/${record.id}`)
        })}>Create reviewed draft →</button>
      </Card>
      <div>
        <Card>
          <h3>Original message</h3>
          <blockquote>
            {job.normalised_text}
          </blockquote>
        </Card>
        <ScamWarning risk={job.risk} />
        <Card>
          <h3>Clarify or negotiate</h3>
          <select value={mode} onChange={e => Mode(e.target.value)}>
            <option value="clarification">Clarification</option>
            <option value="negotiation">Negotiation</option>
          </select>
          <label>Requested terms<textarea value={instructions} onChange={e => I(e.target.value)} /></label>
          <button disabled={a.busy} onClick={() => a.run(async () => M((await api.clarify(job, lang, mode, instructions)).message))}>Generate message</button>
          {message && <>
            <textarea aria-label="Editable message" value={message} onChange={e => M(e.target.value)} />
            <Copy value={message} />
          </>}
        </Card>
      </div>
    </div>
    <Feedback a={a} />
  </>
}
