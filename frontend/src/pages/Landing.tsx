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

export function Landing() {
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
    {[
        {
        title: '01 · Understand offers',
        description: 'Know your job scope, working hours and payment terms before accepting.'
        },
        {
        title: '02 · Identify risks',
        description: 'Spot potential scams, unclear terms and missing information before committing.'
        },
        {
        title: '03 · Track changes',
        description: 'Monitor changes to your agreed terms and keep a record of every revision.'
        },
    ].map(feature => (
        <Card key={feature.title}>
        <h3>{feature.title}</h3>
        <p>{feature.description}</p>
        </Card>
    ))}
    </div>
  </>
}
