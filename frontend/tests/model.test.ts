import { describe, it, expect } from 'vitest';
import { empty, diff, cents, money } from '../src/model';

describe('agreement utilities', () => {
  it('preserves original and identifies changes', () => {
    const a = { ...empty, payment_amount: '150' };
    const b = { ...a, payment_amount: '120' };

    expect(diff(a, b)).toEqual(['payment_amount']);
    expect(a.payment_amount).toBe('150');
  });

  it('uses integer cents', () => {
    expect(money(cents('150.10') - cents('30.05'))).toBe('120.05');
    expect(() => cents('1.001')).toThrow();
  });
});
