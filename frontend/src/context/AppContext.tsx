import { createContext, useContext } from 'react';
import { keys, fields, type Terms } from '../model';
const bm = ['Tajuk kerja', 'Penerangan kerja', 'Pihak pengupah', 'Nama pekerja', 'Tarikh kerja', 'Masa mula', 'Masa tamat', 'Tempoh kerja (jam)', 'Lokasi', 'Tanggungjawab', 'Jumlah upah', 'Mata wang', 'Kaedah bayaran', 'Tarikh bayaran', 'Kewajipan tambahan', 'Faedah'];

export const C = createContext({  
lang: 'ms', setLang: (_s: string) => {
  }, session: false, setSession: (_b: boolean) => {
  }
});

export const useUI = () => {
  const c = useContext(C);
  return { ...c, t: (m: string, e: string) => c.lang === 'ms' ? m : e, label: (k: keyof Terms) => c.lang === 'ms' ? bm[keys.indexOf(k)] : fields[k] }
};
