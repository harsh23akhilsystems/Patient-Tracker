import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import TrackingFacts from './TrackingFacts.jsx';

const now = Date.parse('2030-01-01T10:00:00Z');
const location = { source: 'device', accuracy_m: 10, low_accuracy: false, captured_at: '2030-01-01T09:59:50Z' };
const route = { distance_m: 8200, eta_at: '2030-01-01T10:12:00Z', computed_at: '2030-01-01T09:59:50Z' };
const base = { state: 'live', location, route, routing_status: 'ok', straight_line_m: 6000 };
const show = (changes) => render(<TrackingFacts now={now} tracking={{ ...base, ...changes }} />);

it('shows distance, ETA and age', () => {
  show();
  for (const text of ['8.2 km', '12 min', '10 s ago']) expect(screen.getByText(text)).toBeVisible();
  expect(screen.queryByText(/simulated/i)).toBeNull();
});
it('labels simulated data', () => {
  show({ location: { ...location, source: 'simulated' } });
  expect(screen.getByText(/not real GPS/i)).toBeVisible();
});
it('explains stale data and routing failure', () => {
  show({ state: 'stale', route: null });
  expect(screen.getByText(/out of date/i)).toBeVisible();
  show({ route: null, routing_status: 'unavailable' });
  expect(screen.getByText(/6.0 km away in a straight line/i)).toBeVisible();
});
it('says why there is no distance, and keeps the last known one', () => {
  show({ state: 'not_sharing', location: null, route: null });
  expect(screen.getByText(/not sharing their location/)).toBeVisible();
  show({ state: 'stale', route: null });
  expect(screen.getByText('Last known distance')).toBeVisible();
  expect(screen.getByText('6.0 km')).toBeVisible();
});
it('shows when a patient who is here arrived', () => {
  const none = { ...base, state: 'not_sharing', location: null, route: null };
  render(<TrackingFacts now={now} tracking={none} status="checked_in" arrivedAt="2030-01-01T09:40:00Z" />);
  expect(screen.getByText('Arrived at')).toBeVisible();
  expect(screen.getByText('At the hospital')).toBeVisible();
});
