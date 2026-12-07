import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { auth, demo } from '../api';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';

export function Login({
  initialRegister = false
}: {
  initialRegister?: boolean
}) {
  const { setSession, session, t } = useUI();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [notice, setNotice] = useState(false);
  const [register] = useState(initialRegister);
  const action = useAction();
  const navigate = useNavigate();

  useEffect(() => {
    if (session) navigate('/dashboard', { replace: true });
  }, [session, navigate]);

  const messageForAuthError = (error: unknown) => {
    const message = error instanceof Error ? error.message.toLowerCase() : '';
    if (message.includes('invalid login credentials')) {
      return t('E-mel atau kata laluan tidak betul. Sila cuba lagi.', 'That email and password combination was not recognized. Please try again.');
    }
    if (message.includes('already registered') || message.includes('user already registered')) {
      return t('Akaun dengan e-mel ini sudah wujud. Sila log masuk.', 'An account with this email already exists. Sign in instead.');
    }
    if (message.includes('password')) {
      return t('Kata laluan tidak memenuhi keperluan. Gunakan sekurang-kurangnya 6 aksara.', 'Your password does not meet the requirements. Use at least 6 characters.');
    }
    if (message.includes('rate limit') || message.includes('too many requests')) {
      return t('Terlalu banyak percubaan. Sila tunggu sebentar dan cuba lagi.', 'Too many attempts. Please wait a moment and try again.');
    }
    return t('Kami tidak dapat melengkapkan permintaan ini. Semak butiran anda atau cuba lagi sebentar.', 'We could not complete that request. Check your details or try again shortly.');
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setNotice(false);

    action.run(async () => {
      if (!auth) {
        throw new Error(t('Konfigurasi akaun tidak tersedia.', 'Account configuration is unavailable.'));
      }

      const result = register
        ? await auth.auth.signUp({ email: email.trim(), password })
        : await auth.auth.signInWithPassword({ email: email.trim(), password });

      if (result.error) throw new Error(messageForAuthError(result.error));

      if (result.data.session) {
        setSession(true);
        navigate('/dashboard', { replace: true });
      } else {
        setNotice(true);
      }
    });
  };

  return (
    <section className="auth-page" aria-labelledby="auth-title">
      <div className="auth-shell">
        <aside className="auth-aside">
          <div className="auth-aside-brand">
            <span className="auth-mark" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" />
                <path d="m8.5 12 2.5 2.5 4.5-5" />
              </svg>
            </span>
            <span>Dah Janji<span className="auth-brand-period">.</span></span>
          </div>
          <div className="auth-aside-message">
            <p className="auth-kicker">{t('PERLINDUNGAN PEKERJA', 'WORKER PROTECTION')}</p>
            <h2>{t('Biar jelas sebelum mula kerja.', 'Know the terms before work begins.')}</h2>
            <p className="auth-aside-copy">
              {t(
                'Semak tawaran, fahami persetujuan dan simpan rekod kerja anda di satu tempat.',
                'Review an offer, understand your agreement and keep your work records in one place.'
              )}
            </p>
          </div>
          <div className="auth-aside-note">
            <span className="auth-note-check" aria-hidden="true">✓</span>
            <span>{t('Direka untuk pekerja di Malaysia', 'Made for workers in Malaysia')}</span>
          </div>
        </aside>

        <div className="auth-panel">
          <div className="auth-form-wrap" key={register ? 'register' : 'login'}>
            <p className="auth-mobile-brand">Dah Janji<span>.</span></p>

            {demo ? (
              <>
                <p className="auth-eyebrow">{t('RUANG DEMONSTRASI', 'DEMO WORKSPACE')}</p>
                <h1 id="auth-title">{t('Teruskan ke Dah Janji', 'Continue to Dah Janji')}</h1>
                <p className="auth-intro">{t('Cuba aliran perlindungan pekerja menggunakan data contoh.', 'Explore the worker protection flow with sample data.')}</p>
                <div className="auth-demo-callout">
                  <strong>{t('Mod demonstrasi', 'Demonstration mode')}</strong>
                  <p>{t('Tiada akaun sebenar digunakan. Jangan masukkan maklumat peribadi.', 'No real account is used. Do not enter personal information.')}</p>
                </div>
                <button className="auth-submit" onClick={() => { setSession(true); navigate('/dashboard', { replace: true }); }}>
                  {t('Masuk ke demo', 'Enter demo')}
                  <span aria-hidden="true">→</span>
                </button>
              </>
            ) : notice ? (
              <div className="auth-confirmation" role="status">
                <span className="auth-confirmation-icon" aria-hidden="true">✓</span>
                <p className="auth-eyebrow">{t('SATU LANGKAH LAGI', 'ONE LAST STEP')}</p>
                <h1 id="auth-title">{t('Semak e-mel anda', 'Check your email')}</h1>
                <p className="auth-intro">
                  {t('Kami telah menghantar pautan pengesahan ke', 'We sent a verification link to')} <strong>{email}</strong>. {t('Buka pautan itu untuk mengesahkan akaun anda, kemudian kembali untuk log masuk.', 'Open it to verify your account, then return here to sign in.')}
                </p>
                <Link className="auth-submit auth-link-button" to="/login">{t('Kembali ke log masuk', 'Back to sign in')}</Link>
              </div>
            ) : (
              <>
                <p className="auth-eyebrow">{register ? t('MULAKAN PERJALANAN ANDA', 'GET STARTED') : t('SELAMAT KEMBALI', 'WELCOME BACK')}</p>
                <h1 id="auth-title">{register ? t('Cipta akaun anda', 'Create your account') : t('Log masuk ke akaun anda', 'Sign in to your account')}</h1>
                <p className="auth-intro">
                  {register
                    ? t('Simpan dan urus persetujuan kerja anda dengan lebih yakin.', 'Keep your work agreements organised and clear.')
                    : t('Sambung mengurus tawaran dan persetujuan kerja anda.', 'Pick up where you left off with your offers and agreements.')}
                </p>

                <form className="auth-form" onSubmit={submit}>
                  <label className="auth-field">
                    <span>{t('Alamat e-mel', 'Email address')}</span>
                    <input type="email" autoComplete="email" inputMode="email" required value={email} onChange={event => setEmail(event.target.value)} placeholder="nama@contoh.com" />
                  </label>

                  <label className="auth-field">
                    <span>{t('Kata laluan', 'Password')}</span>
                    <span className="auth-password-wrap">
                      <input type={showPassword ? 'text' : 'password'} autoComplete={register ? 'new-password' : 'current-password'} minLength={6} required value={password} onChange={event => setPassword(event.target.value)} />
                      <button className="auth-password-toggle" type="button" aria-label={showPassword ? t('Sembunyikan kata laluan', 'Hide password') : t('Tunjukkan kata laluan', 'Show password')} aria-pressed={showPassword} onClick={() => setShowPassword(value => !value)}>
                        {showPassword ? t('Sembunyi', 'Hide') : t('Lihat', 'Show')}
                      </button>
                    </span>
                    {register && <small>{t('Gunakan sekurang-kurangnya 6 aksara.', 'Use at least 6 characters.')}</small>}
                  </label>

                  <button className="auth-submit" type="submit" disabled={action.busy}>
                    {action.busy ? <><span className="auth-spinner" aria-hidden="true" />{register ? t('Mencipta akaun...', 'Creating account...') : t('Sedang log masuk...', 'Signing in...')}</> : register ? t('Cipta akaun', 'Create account') : t('Log masuk', 'Sign in')}
                    {!action.busy && <span aria-hidden="true">→</span>}
                  </button>
                  {action.error && <p className="auth-error" role="alert">{action.error}</p>}
                </form>

                <p className="auth-switch">
                  {register ? t('Sudah mempunyai akaun?', 'Already have an account?') : t('Belum mempunyai akaun?', "Don't have an account?")}{' '}
                  <Link to={register ? '/login' : '/register'}>{register ? t('Log masuk', 'Sign in') : t('Cipta akaun', 'Create account')}</Link>
                </p>
              </>
            )}

            <p className="auth-legal">{t('Dengan meneruskan, anda bersetuju menggunakan Dah Janji dengan bertanggungjawab.', 'By continuing, you agree to use Dah Janji responsibly.')}</p>
          </div>
        </div>
      </div>
    </section>
  );
}
