import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { auth, demo } from '../api';
import { useUI } from '../context/AppContext';
import { useAction } from '../hooks/useAction';
import { Card } from '../components/Card';
import { Feedback } from '../components/Feedback';

export function Login({
  initialRegister = false
}: {
  initialRegister?: boolean
}) {
  const { setSession, t } = useUI();

  const [email, E] = useState('');
  const [password, P] = useState('');
  const [register, R] = useState(initialRegister);
  const [notice, N] = useState(false);

  const a = useAction();
  const nav = useNavigate();

  return (
    <div className="narrow">
      <Card>
        <h1>
          {register
            ? t('Daftar', 'Register')
            : t('Log masuk', 'Sign in')}
        </h1>

        {demo ? (
          <>
            <p>
              {t(
                'Sesi demonstrasi — tiada akaun sebenar atau perlindungan keselamatan.',
                'Demo session — no real account or security.'
              )}
            </p>

            <button
              onClick={() => {
                setSession(true);
                nav('/dashboard');
              }}
            >
              {t('Masuk ke demo', 'Enter demo')}
            </button>
          </>
        ) : (
          <form
            onSubmit={e => {
              e.preventDefault();
              N(false);

              a.run(async () => {
                if (!auth) {
                  throw Error(
                    t(
                      'Konfigurasi Supabase tidak tersedia.',
                      'Supabase configuration missing.'
                    )
                  );
                }

                const result = register
                  ? await auth.auth.signUp({
                      email,
                      password
                    })
                  : await auth.auth.signInWithPassword({
                      email,
                      password
                    });

                if (result.error) {
                  throw result.error;
                }

                if (result.data.session) {
                  setSession(true);
                  nav('/dashboard');
                } else {
                  N(true);
                }
              });
            }}
          >
            <label>
              {t('E-mel', 'Email')}

              <input
                type="email"
                required
                value={email}
                onChange={e => E(e.target.value)}
              />
            </label>

            <label>
              {t('Kata laluan', 'Password')}

              <input
                type="password"
                minLength={6}
                required
                value={password}
                onChange={e => P(e.target.value)}
              />
            </label>

            <button disabled={a.busy}>
              {a.busy
                ? t('Sedang diproses...', 'Processing...')
                : t('Teruskan', 'Continue')}
            </button>

            <button
              type="button"
              className="secondary"
              onClick={() => {
                R(!register);
                N(false);
              }}
            >
              {register
                ? t('Log masuk', 'Sign in')
                : t('Cipta akaun', 'Create account')}
            </button>
          </form>
        )}

        {notice && (
          <p>
            {t(
              'Semak e-mel anda untuk mengesahkan pendaftaran.',
              'Check your email to confirm registration.'
            )}
          </p>
        )}

        <Feedback a={a} />
      </Card>
    </div>
  );
}
