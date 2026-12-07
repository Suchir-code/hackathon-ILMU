import React, { useState, useEffect } from 'react';
import { Routes, Route, Navigate, Link } from 'react-router-dom';
import { auth, demo } from './api';
import type { Job } from './model';
import { C } from './context/AppContext';
import { Navbar } from './components/Navbar';
import { Landing } from './pages/Landing';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { Dashboard } from './pages/Dashboard';
import { JobSubmission } from './pages/JobSubmission';
import { JobReview } from './pages/JobReview';
import { AgreementDetail } from './pages/AgreementDetail';
import { EmployerConfirmation } from './pages/EmployerConfirmation';
import { ChangeComparison } from './pages/ChangeComparison';
import { AgreementHistory } from './pages/AgreementHistory';
import { PaymentDashboard } from './pages/PaymentDashboard';
import { Resources } from './pages/Resources';
import { Profile } from './pages/Profile';

export default function App() {
  const [lang, setLang] = useState(
    () => localStorage.getItem('dah-janji-language') === 'en'
      ? 'en'
      : 'ms'
  );

  const [session, setSession] = useState(false);
  const [authReady, setAuthReady] =
    useState(demo || !auth);
  const [job, J] = useState<Job | null>(null);

  const t = (m: string, e: string) =>
    lang === 'ms' ? m : e;

  useEffect(() => {
    localStorage.setItem('dah-janji-language', lang);
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
      if (auth && !demo) {
          let active = true;

          auth.auth.getSession()
              .then(r => {
                  if (active) {
                      setSession(!!r.data.session);
                  }
              })
              .catch(() => {
                  if (active) {
                      setSession(false);
                  }
              })
              .finally(() => {
                  if (active) {
                      setAuthReady(true);
                  }
              });

          const { data } =
              auth.auth.onAuthStateChange(
                  (_e, s) => {
                      if (active) {
                          setSession(!!s);
                          setAuthReady(true);
                      }
                  }
              );

          return () => {
              active = false;
              data.subscription.unsubscribe();
          };
      }
  }, []);

  const guard = (node: React.ReactNode) => {
      if (!authReady) {
          return (
              <p role="status">
                  {t(
                      'Sedang menyemak sesi...',
                      'Checking session...'
                  )}
              </p>
          );
      }

      return session
          ? node
          : <Navigate to="/login" replace />;
  };

  return (
    <C.Provider value={{ lang, setLang, session, setSession }}>

      <Navbar onSignOut={() => J(null)} />

      {demo && (
        <div className="demo">
          {t(
            'MOD DEMONSTRASI · Respons simulasi · Jangan masukkan maklumat peribadi sebenar',
            'DEMO MODE · Simulated responses · Do not submit real personal information'
          )}
        </div>
      )}

      <main>
        <Routes>
          <Route path="/" element={<Landing />} />

          <Route path="/login" element={<Login />} />

          <Route path="/register" element={<Register />} />

          <Route
            path="/dashboard"
            element={guard(<Dashboard />)}
          />

          <Route
            path="/jobs/new"
            element={guard(<JobSubmission onJob={J} />)}
          />

          <Route
            path="/jobs/review"
            element={guard(<JobReview job={job} onJob={J} />)}
          />

          <Route
            path="/agreements/:id"
            element={guard(<AgreementDetail />)}
          />

          <Route
            path="/agreements/:id/changes"
            element={guard(<ChangeComparison />)}
          />

          <Route
            path="/agreements/:id/history"
            element={guard(<AgreementHistory />)}
          />

          <Route
            path="/agreements/:id/payments"
            element={guard(<PaymentDashboard />)}
          />

          <Route
            path="/confirm/:token"
            element={<EmployerConfirmation />}
          />

          <Route
              path="/profile"
              element={guard(<Profile />)}
          />

          <Route
            path="/resources"
            element={<Resources />}
          />

          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>

      <footer className="site-footer">

        <div className="footer-content">

          <div className="footer-brand">

            <Link to="/" className="footer-logo">
              Dah Janji.
            </Link>

            <p>
              {t(
                'Sah dulu, baru kerja.',
                'Confirm first, then work.'
              )}
            </p>

            <small>
              {t(
                'Sebelum kerja. Semasa kerja. Sehingga bayaran diterima.',
                'Before work. During work. Until payment.'
              )}
            </small>

          </div>

          <div className="footer-links">

            <strong>
              {t('Terokai', 'Explore')}
            </strong>

            <Link to="/">
              {t('Laman utama', 'Home')}
            </Link>

            <Link to="/resources">
              {t('Sumber pekerja', 'Worker resources')}
            </Link>

            <Link to={session ? '/dashboard' : '/login'}>
              {session
                ? t('Papan pemuka', 'Dashboard')
                : t('Log masuk', 'Sign in')}
            </Link>

          </div>

          <div className="footer-about">

            <strong>
              {t(
                'Dibina untuk pekerja',
                'Built for workers'
              )}
            </strong>

            <p>
              {t(
                'Membantu pekerja memahami tawaran, mengenal pasti risiko dan menyimpan persetujuan kerja.',
                'Helping workers understand offers, identify risks and keep records of work agreements.'
              )}
            </p>

          </div>

        </div>

        <div className="footer-bottom">

          <span>
            © {new Date().getFullYear()} Dah Janji.
          </span>

          <span>
            {t(
              'Bantuan AI, bukan nasihat undang-undang.',
              'AI assistance, not legal advice.'
            )}
          </span>

        </div>

      </footer>


    </C.Provider>
  );
}
