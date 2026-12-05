import { Link } from 'react-router-dom';
import { auth } from '../api';
import { useUI } from '../context/AppContext';

export function Navbar({
  onSignOut,
}: {
  onSignOut: () => void;
}) {
  const {
    lang,
    setLang,
    session,
    setSession,
    t,
  } = useUI();

  return (
    <header className="site-header">

      <Link className="brand brand-new" to="/">

        <div className="brand-symbol">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" />
            <path d="m8.5 12 2.5 2.5 4.5-5" />
          </svg>
        </div>

        <div className="brand-text">
          Dah Janji.

          <small>
            {t(
              'Sah Dulu, Baru Kerja.',
              'Confirm First, Then Work.'
            )}
          </small>
        </div>

      </Link>

      <nav className="site-nav">

        {session && (
            <>
                <Link to="/dashboard">
                    {t('Papan pemuka', 'Dashboard')}
                </Link>

                <Link to="/jobs/new">
                    {t('Tawaran baharu', 'New offer')}
                </Link>

                <Link to="/profile">
                    {t('Profil', 'Profile')}
                </Link>
            </>
        )}

        <Link to="/resources">
          {t('Sumber', 'Resources')}
        </Link>

        <div className="language-selector">

          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" />
            <path d="M3 12h18" />
            <ellipse
              cx="12"
              cy="12"
              rx="4"
              ry="9"
            />
          </svg>

          <select
            aria-label={t('Bahasa', 'Language')}
            value={lang}
            onChange={e => setLang(e.target.value)}
          >
            <option value="ms">BM</option>
            <option value="en">EN</option>
          </select>

        </div>

        {session ? (
          <button
            className="secondary nav-auth"
            onClick={async () => {
              await auth?.auth.signOut();
              setSession(false);
              onSignOut();
            }}
          >
            {t('Log keluar', 'Sign out')}
          </button>
        ) : (
          <Link
            className="button nav-auth"
            to="/login"
          >
            {t('Log masuk', 'Sign in')}
          </Link>
        )}

      </nav>
    </header>
  );
}
