import { useState } from 'react';

export function useAction() {
  const [busy, B] = useState(false), [error, E] = useState('');
  return {    
busy, error, run: async (fn: () => Promise<void>) => {
      B(true);
      E('');
      try {
        await fn()
      } catch (e) {
        E(e instanceof Error ? e.message : 'Request failed')
      } finally {
        B(false)
      }
    }  
}
}
