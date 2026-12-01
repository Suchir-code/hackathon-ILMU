import React, { useState, useEffect, createContext, useContext } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Routes, Route, Link, useNavigate, useParams, Navigate } from 'react-router-dom';
import { api, auth, demo } from './api';
import { fields, keys, sample, updateSample, diff, cents, money, type Job, type Agreement, type Terms, type Comparison, type Version } from './model';
import './style.css';


const bm = ['Tajuk kerja', 'Penerangan kerja', 'Pihak pengupah', 'Nama pekerja', 'Tarikh kerja', 'Masa mula', 'Masa tamat', 'Tempoh kerja (jam)', 'Lokasi', 'Tanggungjawab', 'Jumlah upah', 'Mata wang', 'Kaedah bayaran', 'Tarikh bayaran', 'Kewajipan tambahan', 'Faedah'];

const C = createContext({  
lang: 'ms', setLang: (_s: string) => {
  }, session: false, setSession: (_b: boolean) => {
  }
});

const useUI = () => {
  const c = useContext(C);
  return { ...c, t: (m: string, e: string) => c.lang === 'ms' ? m : e, label: (k: keyof Terms) => c.lang === 'ms' ? bm[keys.indexOf(k)] : fields[k] }
};


function useAction() {
  const [busy, B] = useState(false), [error, E] = useState('');
  return {    
busy, error, run: async (fn: () => Promise<void>) => {
      B(true);
      E('');
      try {
        await fn()
      } catch (e) {
        E(e instanceof Error ? e.message : 'Request failed')
      } finally {
        B(false)
      }
    }  
}
}

function Feedback({ a }: { a: ReturnType<typeof useAction> }) {
  return <>
    {a.busy && <p role="status">Processing…</p>}
    {a.error && <p role="alert" className="alert">
      {a.error}
    </p>}
  </>
}
;

function Card({ children }: { children: React.ReactNode }) {
  return <section className="card">
    {children}
  </section>
}

function TermsView({ terms }: { terms: Terms }) {
  const { label, t } = useUI();
  return <dl>
    {keys.map(k => <div key={k}>
      <dt>
        {label(k)}
      </dt>
      <dd>
        {terms[k] || t('Belum dinyatakan', 'Not specified')}
      </dd>
    </div>)}
  </dl>
}

function Copy({ value }: { value: string }) {
  const a = useAction();
  const [ok, S] = useState(false);
  return <>
    <button className="secondary" onClick={() => a.run(async () => {
      await navigator.clipboard.writeText(value);
      S(true)
    })}>
      {ok ? 'Copied' : 'Copy / Salin'}
    </button>
    <Feedback a={a} />
  </>
}


function Landing() {
  const { t } = useUI();
  return <>
    <div className="hero">
      <div>
        <span className="eyebrow">MALAYSIA · WORKER PROTECTION</span>
        <h1>
          {t('Janji jelas. Kerja lebih yakin.', 'Clear promises. Confident work.')}
        </h1>
        <p>
          {t('Semak tawaran, fahami risiko dan simpan persetujuan kerja anda.', 'Understand offers, identify risks and keep your agreements.')}
        </p>
        <Link className="button" to="/login">{t('Mula sekarang', 'Get started')} →</Link>
      </div>
      <Card>
        <small>CONTOH / EXAMPLE</small>
        <h2>Event setup</h2>
        <h1>RM150</h1>
        <p>6 hours · Same-day payment</p>
        <span className="pill">Reviewed terms</span>
      </Card>
    </div>
    <div className="grid three">
      {['01 · Understand offers', '02 · Identify risks', '03 · Track changes'].map(x => <Card key={x}>
        <h3>
          {x}
        </h3>
        <p>Before work. During work. Until payment.</p>
      </Card>)}
    </div>
  </>
}


function Login() {
  const { setSession, t } = useUI();
  const [email, E] = useState(''), [password, P] = useState(''), [register, R] = useState(false), [notice, N] = useState('');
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


function Dashboard() {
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
      {items.map(x => <Card key={x.id}>
        <span className="pill">
          {x.status.replaceAll('_', ' ')}
        </span>
        <h2>
          {x.versions.at(-1)?.terms.job_title || 'Untitled job'}
        </h2>
        <p>RM {x.versions.at(-1)?.terms.payment_amount || '—'}</p>
        <Link to={`/agreements/${x.id}`}>View agreement →</Link>
      </Card>)}
    </div>
  </>
}


function Submit({ onJob }: { onJob: (j: Job) => void }) {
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


function Review({ job, onJob }: { job: Job | null; onJob: (j: Job) => void }) {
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
        <Card>
          <h3>Scam assessment</h3>
          <span className="pill">
            {job.risk.assessment_status.replaceAll('_', ' ')}
          </span>
          <p>
            {job.risk.explanation}
          </p>
          {job.risk.risk_indicators.map(x => <p key={x.label}>
            <strong>
              {x.label}
            </strong>
            <br />
            {x.explanation}
          </p>)}
          <p className="muted">No assessment guarantees legitimacy.</p>
        </Card>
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


function useAgreement() {
  const { id = '' } = useParams();
  const [record, S] = useState<Agreement | null>(null);
  const a = useAction();
  useEffect(() => {
    a.run(async () => S(await api.detail(id)))
  }, [id]);
  return { id, record, S, a }
}


function Detail() {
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


function PublicConfirm() {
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


function Changes() {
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
      {diff(base.terms, comparison.proposed_terms).map(k => <div key={k}>
        <h3>
          {fields[k]}
        </h3>
        <div className="grid">
          <div className="old">
            <small>Confirmed original</small>
            <p>
              {base.terms[k] || '—'}
            </p>
          </div>
          <div className="new">
            <small>Proposed change</small>
            <p>
              {comparison.proposed_terms[k] || '—'}
            </p>
          </div>
        </div>
      </div>)}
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


function History() {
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


function Payment() {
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


function App() {
  const [lang, setLang] = useState('ms'), [session, setSession] = useState(false), [job, J] = useState<Job | null>(null);
  useEffect(() => {
    if (auth && !demo) {
      auth.auth.getSession().then(r => setSession(!!r.data.session));
      const { data } = auth.auth.onAuthStateChange((_e, s) => setSession(!!s));
      return () => data.subscription.unsubscribe()
    }
  }, []);
  const guard = (node: React.ReactNode) => session ? node : <Navigate to="/login" />;
  return <C.Provider value={{ lang, setLang, session, setSession }}>
    <header>
      <Link className="brand" to="/">◈ Dah Janji.<small>Sah dulu, baru kerja.</small></Link>
      <nav>
        {session && <>
          <Link to="/dashboard">Dashboard</Link>
          <Link to="/jobs/new">New offer</Link>
        </>}
        <Link to="/resources">Resources</Link>
        <select aria-label="Language" value={lang} onChange={e => setLang(e.target.value)}>
          <option value="ms">BM</option>
          <option value="en">EN</option>
        </select>
        {session ? <button className="secondary" onClick={async () => {
          await auth?.auth.signOut();
          setSession(false);
          J(null)
        }}>Sign out</button> : <Link to="/login">Sign in</Link>}
      </nav>
    </header>
    {demo && <div className="demo">DEMO MODE · simulated responses · do not submit real personal information</div>}
    <main>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={guard(<Dashboard />)} />
        <Route path="/jobs/new" element={guard(<Submit onJob={J} />)} />
        <Route path="/jobs/review" element={guard(<Review job={job} onJob={J} />)} />
        <Route path="/agreements/:id" element={guard(<Detail />)} />
        <Route path="/agreements/:id/changes" element={guard(<Changes />)} />
        <Route path="/agreements/:id/history" element={guard(<History />)} />
        <Route path="/agreements/:id/payments" element={guard(<Payment />)} />
        <Route path="/confirm/:token" element={<PublicConfirm />} />
        <Route path="/resources" element={<Card>
          <h1>Worker resources</h1>
          <p>Official links will be added after team verification. No personalised legal advice.</p>
        </Card>} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </main>
    <footer>Dah Janji · Before work. During work. Until payment.</footer>
  </C.Provider>
}


createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>
);