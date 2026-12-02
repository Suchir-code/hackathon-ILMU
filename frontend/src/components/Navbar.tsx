import { Link } from 'react-router-dom';
import { auth } from '../api';
import { useUI } from '../context/AppContext';

export function Navbar({ onSignOut }: { onSignOut: () => void }) {
  const { lang, setLang, session, setSession, t } = useUI();

  return (
    <header>
      <Link className="brand" to="/">
        ◈ Dah Janji.
        <small>
          {t('Sah Dulu, Baru Kerja.', 'Confirm First, Then Work.')}
        </small>
      </Link>

      <nav>
        {session && (
          <>
            <Link to="/dashboard">
              {t('Papan pemuka', 'Dashboard')}
            </Link>

            <Link to="/jobs/new">
              {t('Tawaran baharu', 'New offer')}
            </Link>
          </>
        )}

        <Link to="/resources">
          {t('Sumber', 'Resources')}
        </Link>

        <select
          aria-label={t('Bahasa', 'Language')}
          value={lang}
          onChange={e => setLang(e.target.value)}
        >
          <option value="ms">BM</option>
          <option value="en">EN</option>
        </select>

        {session ? (
          <button
            className="secondary"
            onClick={async () => {
              await auth?.auth.signOut();
              setSession(false);
              onSignOut();
            }}
          >
            {t('Log keluar', 'Sign out')}
          </button>
        ) : (
          <Link to="/login">
            {t('Log masuk', 'Sign in')}
          </Link>
        )}
      </nav>
    </header>
  );
}
