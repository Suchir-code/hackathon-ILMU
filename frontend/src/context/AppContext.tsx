import { createContext, useContext } from 'react';
import { keys, fields, type Terms } from '../model';

const bm = [
  'Tajuk kerja',
  'Penerangan kerja',
  'Pihak pengupah',
  'Nama pekerja',
  'Tarikh kerja',
  'Masa mula',
  'Masa tamat',
  'Tempoh kerja (jam)',
  'Lokasi',
  'Tanggungjawab',
  'Jumlah upah',
  'Mata wang',
  'Kaedah bayaran',
  'Tarikh bayaran',
  'Kewajipan tambahan',
  'Faedah',
];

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
        ? bm[keys.indexOf(k)]
        : fields[k],

    translate: (value: string) =>
      c.lang === 'ms'
        ? dynamicTranslations[value] ?? value
        : value,
  };
};
