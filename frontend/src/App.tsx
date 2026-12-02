import React, { useState, useEffect } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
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
export default function App() {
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
    <Navbar onSignOut={() => J(null)} />
    {demo && <div className="demo">DEMO MODE · simulated responses · do not submit real personal information</div>}
    <main>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/dashboard" element={guard(<Dashboard />)} />
        <Route path="/jobs/new" element={guard(<JobSubmission onJob={J} />)} />
        <Route path="/jobs/review" element={guard(<JobReview job={job} onJob={J} />)} />
        <Route path="/agreements/:id" element={guard(<AgreementDetail />)} />
        <Route path="/agreements/:id/changes" element={guard(<ChangeComparison />)} />
        <Route path="/agreements/:id/history" element={guard(<AgreementHistory />)} />
        <Route path="/agreements/:id/payments" element={guard(<PaymentDashboard />)} />
        <Route path="/confirm/:token" element={<EmployerConfirmation />} />
        <Route path="/resources" element={<Resources />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </main>
    <footer>Dah Janji · Before work. During work. Until payment.</footer>
  </C.Provider>
}
