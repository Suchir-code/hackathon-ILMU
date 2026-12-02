import { Link } from 'react-router-dom';
import { auth } from '../api';
import { useUI } from '../context/AppContext';
export function Navbar({ onSignOut }: { onSignOut: () => void }) { const { lang, setLang, session, setSession } = useUI(); return <header>
      <Link className="brand" to="/">◈ Dah Janji.<small>Sah Dulu, Baru Kerja.</small></Link>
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
          onSignOut()
        }}>Sign out</button> : <Link to="/login">Sign in</Link>}
      </nav>
    </header>; }
