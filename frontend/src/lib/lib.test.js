import { describe, expect, it } from 'vitest';
import { formatAgo, formatDistance, formatEta, initials } from './format.js';
import { advance, createSimulator, distanceM } from './simulator.js';

const NOW = Date.parse('2030-01-01T10:00:00Z');
const at = (s) => new Date(NOW + s * 1000).toISOString();

describe('format', () => {
  it('formats distance, ETA and age', () => {
    expect([null, 344, 12345].map(formatDistance)).toEqual(['–', '340 m', '12.3 km']);
    expect([-60, 20, 600, 4500].map((s) => formatEta(at(s), NOW)))
      .toEqual(['under 1 min', 'under 1 min', '10 min', '1 h 15 min']);
    expect([0, -30, -150, -7300].map((s) => formatAgo(at(s), NOW)))
      .toEqual(['just now', '30 s ago', '2 min ago', '2 h ago']);
  });
  it('strips markup from initials', () => {
    expect(initials('Vikram Singh')).toBe('VS');
    expect(initials('<img src=x>')).toBe('IS');
  });
});

describe('simulator', () => {
  const path = [[0, 0], [0, 0.01], [0, 0.02]];
  it('moves the requested distance along the path', () => {
    const rest = advance(path, 1500);
    expect(rest).toHaveLength(2);
    expect(distanceM([0, 0], rest[0])).toBeCloseTo(1500, 0);
    expect(advance(path, 1e6)).toEqual([[0, 0.02]]);
  });
  it('labels every reading, follows the road and ends at the hospital', () => {
    const sim = createSimulator({
      origin: { lat: 0, lng: 0 }, hospital: { lat: 0, lng: 0.02 }, metresPerReading: 1200,
    });
    expect(sim.read()).toMatchObject({ lat: 0, lng: 0, source: 'simulated' });
    sim.followRoad([[0, 0], [0.005, 0.01], [0, 0.02]]);
    expect(sim.read().lat).toBeGreaterThan(0.004);
    expect([sim.read(), sim.read()].at(-1)).toMatchObject({ lat: 0, lng: 0.02, source: 'simulated' });
  });
});
