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

export function JobSubmission({ onJob }: { onJob: (j: Job) => void }) {
  const [text, T] = useState(''), [file, F] = useState<File | null>(null), [mode, M] = useState('text'), [preview, V] = useState('');
  const a = useAction(), nav = useNavigate(), { t } = useUI();
  useEffect(() => {
    if (!file) return;
    const u = URL.createObjectURL(file);
    V(u);
    return () => URL.revokeObjectURL(u)
  }, [file]);
  return <>
    <small>01 / 04</small>
    <h1>
      {t('Semak tawaran kerja', 'Submit job offer')}
    </h1>
    <Card>
      <div className="tabs">
        {['text', 'image', 'voice'].map(m => <button className={mode === m ? '' : 'secondary'} key={m} onClick={() => {
          M(m);
          F(null)
        }}>
          {m}
        </button>)}
      </div>
      {mode === 'text' ? <>
        <label>WhatsApp / job message<textarea value={text} onChange={e => T(e.target.value)} placeholder="Paste your job offer…" /></label>
        <button className="secondary" onClick={() => a.run(async () => T(await navigator.clipboard.readText()))}>Paste clipboard</button>
        <button className="secondary" onClick={() => T(sample)}>Use demo example</button>
      </> : <>
        <label>Upload {mode}<input type="file" accept={mode === 'image' ? 'image/png,image/jpeg,image/webp' : 'audio/*'} onChange={e => F(e.target.files?.[0] || null)} /></label>
        {file && <p>
          {file.name}
        </p>}
        {file && mode === 'image' && <img className="preview" src={preview} alt="Selected screenshot" />}
        {mode === 'voice' && <p>Optional P1; requires transcription service.</p>}
      </>}
      <p className="muted">Remove IC numbers, OTPs and banking details before submission.</p>
      <button disabled={a.busy} onClick={() => a.run(async () => {
        if (mode === 'text' && !text.trim()) throw Error('Enter a job message.');
        if (mode !== 'text' && (!file || file.size > 10 * 1024 * 1024 || !(mode === 'image' ? ['image/png', 'image/jpeg', 'image/webp'].includes(file.type) : file.type.startsWith('audio/')))) throw Error('Select a supported file under 10 MB.');
        onJob(await api.analyse(text, mode === 'text' ? null : file));
        nav('/jobs/review')
      })}>Analyse offer →</button>
      <Feedback a={a} />
    </Card>
  </>
}
