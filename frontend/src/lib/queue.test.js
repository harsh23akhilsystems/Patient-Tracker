import { describe, expect, it } from 'vitest';
import { FILTERS, holdOrder, orderQueue } from './queue.js';
import { lateText, timing, turnText, whereabouts } from './wording.js';

const at = (min) => new Date(Date.parse('2030-01-01T10:20:00Z') + min * 60000).toISOString();
const patient = (id, scheduled, { status = 'scheduled', state = 'not_sharing', cls = 'unknown', route = null, ...queue } = {}) => ({
  id, status, doctor_name: 'Dr. A', scheduled_at: at(scheduled), tracking: { state, route }, in_hospital: ['checked_in', 'in_progress'].includes(status), assessment: { classification: cls },
  queue: { number: 1, new_number: 1, ahead: 0, expected_start: null, arrived_at: null, minutes_late: 0, is_late: false, ...queue },
});
const queue = [
  patient('done', -40, { status: 'completed' }),
  patient('silent', -20, { is_late: true, minutes_late: 20 }),
  patient('late', 10, { state: 'live', cls: 'delayed', route: {}, is_late: true, minutes_late: 18, expected_start: at(28), ahead: 1 }),
  patient('now', 5, { status: 'in_progress', expected_start: at(-3) }),
  patient('here', 30, { status: 'checked_in', cls: 'arrived', arrived_at: at(-2), expected_start: at(12), ahead: 0 }),
];
const ids = (list) => list.map((a) => a.id);

describe('order', () => {
  it('follows arrival, with finished visits at the end', () => {
    expect(ids(orderQueue(queue, 'new'))).toEqual(['now', 'here', 'late', 'silent', 'done']);
  });
  it('follows the appointment when asked', () => {
    expect(ids(orderQueue(queue, 'actual'))).toEqual(['done', 'silent', 'now', 'late', 'here']);
  });
});

it('keeps rows still while they are pointed at', () => {
  expect(ids(holdOrder(queue, ['here', 'late', 'done', 'silent']))).toEqual(['here', 'late', 'done', 'silent', 'now']);
  expect(holdOrder(queue, null)).toBe(queue);
});

it('puts equal appointment times in the order of their numbers', () => {
  const pair = [patient('second', 0, { number: 2 }), patient('first', 0, { number: 1 })];
  expect(ids(orderQueue(pair, 'actual'))).toEqual(['first', 'second']);
});

it('filters by what is happening to the patient', () => {
  const shown = Object.fromEntries(FILTERS.map((f) => [f.key, ids(queue.filter(f.test))]));
  expect(shown).toEqual({
    all: ids(queue), late: ['silent', 'late'], on_the_way: ['late'], here: ['here'],
    in_progress: ['now'], no_location: ['silent'], completed: ['done'], no_show: [],
  });
});

it('puts turns and lateness in words', () => {
  const [done, silent, late, , here] = queue;
  expect(turnText(done)).toBeNull();
  expect(turnText(silent)).toBe('No arrival news, placed last');
  expect(turnText(late)).toMatch(/^Turn about .+, 1 ahead$/);
  expect(turnText(here)).toMatch(/, next$/);
  expect(turnText(here, true)).toMatch(/, next for Dr\. A$/);
  expect(lateText({ ...late, tracking: { state: 'stale', route: null } })).toBe('Last estimate: 18 min late');
  expect(lateText(silent)).toBe('20 min late, no news');
  expect(lateText(late)).toBe('Will be 18 min late');
  expect(lateText(here)).toMatch(/^Arrived [^,]+$/);
});

it('says who is in hospital and how far away the others are', () => {
  const away = (metres, here = false) => whereabouts({
    status: 'scheduled', in_hospital: here, tracking: { state: 'live', location: {}, straight_line_m: metres },
  });
  expect(away(20, true)).toMatchObject({ label: 'In hospital' });
  expect(away(20, true).distance).toBeUndefined();
  expect(away(50.2)).toMatchObject({ label: 'Not in hospital', distance: '51 m away' });
  expect(away(6000)).toMatchObject({ label: 'Not in hospital', distance: '6.0 km away' });
  const [done, silent, , now, here] = queue;
  expect([done, silent, now, here].map((a) => whereabouts(a).label))
    .toEqual(['Visit finished', 'Not known', 'In hospital', 'In hospital']);
});

it('says who is out of time, and who to contact', () => {
  const [done, silent, late, , here] = queue;
  expect(timing(silent)).toMatchObject({ label: 'Out of time', detail: '20 min late', contact: true });
  expect(timing(late)).toMatchObject({ label: 'Out of time', contact: true });
  // Late, but already here or finished: nobody needs to call.
  const arrivedLate = { ...here, queue: { ...here.queue, is_late: true, minutes_late: 27 } };
  expect(timing(arrivedLate)).toMatchObject({ label: 'Out of time', contact: false });
  expect(timing({ ...silent, in_hospital: true }).contact).toBe(false);
  expect(timing({ ...done, queue: { ...done.queue, is_late: true, minutes_late: 9 } }).contact).toBe(false);
  expect(timing(here).label).toBe('In time');
  expect(timing(patient('later', 40)).label).toBe('Not due yet');
  expect(timing(patient('coming', 40, { state: 'live', route: {} })).label).toBe('In time');
  expect(timing(patient('gone', -40, { status: 'no_show', is_late: true }))).toBeNull();
});
