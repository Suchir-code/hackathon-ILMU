import { createContext, useContext } from 'react';
import { fields, type Terms, type Key } from '../model';

const bm: Record<Key, string> = {
    job_title: 'Tajuk kerja',
    job_description: 'Penerangan kerja',
    hiring_party: 'Pihak pengupah',
    worker_name: 'Nama pekerja',
    work_date: 'Tarikh kerja',
    start_time: 'Masa mula',
    end_time: 'Masa tamat',
    working_duration: 'Tempoh kerja',
    work_location: 'Lokasi',
    responsibilities: 'Tanggungjawab',
    payment_amount: 'Jumlah upah',
    payment_unit: 'Unit bayaran',
    currency: 'Mata wang',
    payment_method: 'Kaedah bayaran',
    payment_deadline: 'Tarikh bayaran',
    additional_obligations: 'Kewajipan tambahan',
    benefits: 'Faedah',
};

const dynamicTranslations: Record<string, string> = {
  'Hiring party unknown':
    'Identiti pihak pengupah tidak diketahui',

  'The message does not identify the hiring party.':
    'Mesej tersebut tidak menyatakan identiti pihak pengupah.',

  'Sample assessment only; no live scam analysis.':
    'Penilaian contoh sahaja; tiada analisis penipuan sebenar.',

  'Sample: payment decreases by RM30 and duration increases by 3 hours.':
    'Contoh: bayaran berkurangan sebanyak RM30 dan tempoh kerja meningkat sebanyak 3 jam.',
};

export const C = createContext({
  lang: 'ms',

  setLang: (_s: string) => {},

  session: false,

  setSession: (_b: boolean) => {},
});

export const useUI = () => {
  const c = useContext(C);

  return {
    ...c,

    t: (m: string, e: string) =>
      c.lang === 'ms' ? m : e,

    label: (k: keyof Terms) =>
        c.lang === 'ms'
            ? bm[k]
            : fields[k],

    translate: (value: string) =>
      c.lang === 'ms'
        ? dynamicTranslations[value] ?? value
        : value,
  };
};
