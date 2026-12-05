import type React from 'react';

export function Card({ children }: { children: React.ReactNode }) {
  return (
    <section className="card">
      {children}
    </section>
  );
}