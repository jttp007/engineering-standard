import { BUDGET_MAX_MINOR, formatMinor, NAME_MAX, parseProject, toMinorUnits } from '../src/validation';

// The full rule set is tested in the web examples; these cases pin the copy used on the phone.
describe('parseProject', () => {
  it('trims the name and converts the budget to minor units without floating point', () => {
    expect(parseProject({ name: '  Apollo ', budget: ' 1250.5 ' })).toEqual({ ok: true, data: { name: 'Apollo', budgetMinor: 125050 } });
    expect(toMinorUnits('0.29')).toBe(29);
  });

  it('reports each field once, in the words the form shows', () => {
    expect(parseProject({ name: ' ', budget: '' })).toEqual({ ok: false, errors: { name: 'Enter a project name.', budget: 'Enter a budget.' } });
    expect(parseProject({ name: 'x'.repeat(NAME_MAX + 1), budget: '1' })).toEqual({ ok: false, errors: { name: `Use ${NAME_MAX} characters or fewer.` } });
  });

  it.each(['1e3', '-5', '1.234', '12,50', '12.', '.5', 'Infinity', '12345678'])('refuses the budget %p', (budget) => {
    expect(parseProject({ name: 'A', budget })).toEqual({ ok: false, errors: { budget: 'Enter an amount such as 1250 or 1250.50.' } });
  });

  it('keeps the budget inside its range', () => {
    expect(parseProject({ name: 'A', budget: '0.00' })).toEqual({ ok: false, errors: { budget: 'Enter an amount from 0.01 to 1,000,000.00.' } });
    expect(parseProject({ name: 'A', budget: '1000000.00' })).toEqual({ ok: true, data: { name: 'A', budgetMinor: BUDGET_MAX_MINOR } });
  });

  it('formats minor units for display', () => {
    expect(formatMinor(125050)).toBe('$1250.50');
  });
});
