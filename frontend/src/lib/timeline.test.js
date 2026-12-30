import { expect, it } from 'vitest';
import { buildAxis, gapText } from './timeline.js';

const NOW = Date.parse('2030-01-01T10:20:00Z');
const at = (min) => new Date(NOW + min * 60000).toISOString();
const visit = (scheduled, eta, status = 'scheduled') => ({
  status, scheduled_at: at(scheduled), tracking: { route: eta == null ? null : { eta_at: at(eta) } },
});

it('starts at now and fits every appointment and arrival', () => {
  const axis = buildAxis([visit(10, 28), visit(90, 22), visit(-45, null, 'completed')], NOW);
  expect(axis.nowAt).toBe(0);
  for (const t of [10, 28, 90]) {
    expect(axis.position(NOW + t * 60000)).toBeGreaterThan(0);
    expect(axis.position(NOW + t * 60000)).toBeLessThan(100);
  }
  expect(axis.ticks.length).toBeGreaterThan(2);
  expect(axis.ticks.length).toBeLessThanOrEqual(6);
});
it('reaches back for overdue visits and caps distant ones', () => {
  const axis = buildAxis([visit(-20), visit(900)], NOW);
  expect(axis.nowAt).toBeGreaterThan(0);
  expect(axis.end - NOW).toBe(4 * 3600000);
});
it('works with an empty queue', () => {
  expect(buildAxis([], NOW).end - NOW).toBe(3600000);
});
it('describes lateness', () => {
  expect(gapText(at(10), at(28))).toBe('18 min late');
  expect(gapText(at(90), at(22))).toBe('1 h 8 min early');
  expect(gapText(at(5), at(5))).toBe('Right on time');
});
