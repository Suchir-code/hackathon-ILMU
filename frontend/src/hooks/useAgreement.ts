import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../api';
import type { Agreement } from '../model';
import { useAction } from './useAction';

export function useAgreement() {
  const { id = '' } = useParams();
  const [record, S] = useState<Agreement | null>(null);
  const a = useAction();
  useEffect(() => {
    a.run(async () => S(await api.detail(id)))
  }, [id]);
  return { id, record, S, a }
}
