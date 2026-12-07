import { useEffect, useState } from 'react';
import {
  Link,
  NavLink,
  useLocation,
} from 'react-router-dom';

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

  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  const navItems = [
    ...(session
      ? [
          {
            path: '/dashboard',
            label: t('Papan pemuka', 'Dashboard'),
          },
          {
            path: '/jobs/new',
            label: t('Tawaran baharu', 'New offer'),
          },
          {
            path: '/profile',
            label: t('Profil', 'Profile'),
          },
        ]
      : []),
    {
      path: '/resources',
      label: t('Sumber', 'Resources'),
    },
  ];

  return (
    <header className="dj-header">

      <div className="dj-nav-container">

        {/* Brand */}

        <Link
          className="dj-brand"
          to="/"
          onClick={() => setMenuOpen(false)}
        >

          <span className="dj-brand-mark">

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

          </span>

          <span className="dj-brand-name">
            Dah Janji<span>.</span>
          </span>

        </Link>

        {/* Navigation links */}

        <nav
          id="dj-main-navigation"
          className={`dj-nav-links ${
            menuOpen ? 'is-open' : ''
          }`}
          aria-label={t(
            'Navigasi utama',
            'Main navigation'
          )}
        >

          {navItems.map(item => (

            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                `dj-nav-link ${
                  isActive ? 'is-active' : ''
                }`
              }
              onClick={() => setMenuOpen(false)}
            >
              {item.label}
            </NavLink>

          ))}

        </nav>

        {/* Language and authentication */}

        <div className="dj-nav-actions">

          <div
            className="dj-language-switch"
            role="group"
            aria-label={t('Bahasa', 'Language')}
          >

            <button
              type="button"
              className={
                lang === 'ms' ? 'is-selected' : ''
              }
              aria-pressed={lang === 'ms'}
              aria-label="Bahasa Melayu"
              onClick={() => setLang('ms')}
            >
              BM
            </button>

            <button
              type="button"
              className={
                lang === 'en' ? 'is-selected' : ''
              }
              aria-pressed={lang === 'en'}
              aria-label="English"
              onClick={() => setLang('en')}
            >
              EN
            </button>

          </div>

          {session ? (

            <button
              type="button"
              className="dj-sign-out"
              onClick={async () => {
                await auth?.auth.signOut();
                setSession(false);
                setMenuOpen(false);
                onSignOut();
              }}
            >
              {t('Log keluar', 'Sign out')}
            </button>

          ) : (

            <Link
              className="dj-sign-in"
              to="/login"
            >
              {t('Log masuk', 'Sign in')}
            </Link>

          )}

          {/* Mobile menu */}

          <button
            type="button"
            className="dj-menu-toggle"
            aria-label={
              menuOpen
                ? t('Tutup menu', 'Close menu')
                : t('Buka menu', 'Open menu')
            }
            aria-expanded={menuOpen}
            aria-controls="dj-main-navigation"
            onClick={() =>
              setMenuOpen(previous => !previous)
            }
          >

            <svg
              width="22"
              height="22"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              aria-hidden="true"
            >

              {menuOpen ? (
                <path d="M6 6l12 12M18 6L6 18" />
              ) : (
                <path d="M4 6h16M4 12h16M4 18h16" />
              )}

            </svg>

          </button>

        </div>

      </div>

    </header>
  );
}
