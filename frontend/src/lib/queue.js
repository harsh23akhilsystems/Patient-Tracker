import { isClosed } from './timeline.js';

export { isClosed };

export const isWaiting = (a) => ['scheduled', 'checked_in'].includes(a.status);
const isHere = (a) => a.in_hospital && a.status !== 'in_progress'; // that one has its own filter

/** One patient can be in several: someone on the way may also be late. */
export const FILTERS = [
  ['all', 'All', () => true],
  ['late', 'Late', (a) => isWaiting(a) && a.queue.is_late],
  ['on_the_way', 'On the way', (a) => a.status === 'scheduled' && a.tracking.state === 'live' && !isHere(a)],
  ['here', 'In hospital', isHere],
  ['in_progress', 'In consultation', (a) => a.status === 'in_progress'],
  ['no_location', 'No live location', (a) => a.status === 'scheduled' && a.tracking.state !== 'live' && !isHere(a)],
  ['completed', 'Completed', (a) => a.status === 'completed'],
  ['no_show', 'No-show', (a) => a.status === 'no_show'],
].map(([key, label, test]) => ({ key, label, test }));

/** The test of one filter, by its key. */
export const matches = (key) => FILTERS.find((f) => f.key === key).test;

/** By arrival: in consultation, then by turn, then no news, then finished visits.
 *  The server plans the turns; this only sorts by them. */
export function orderQueue(appointments, by) {
  const appointmentTime = (a) => Date.parse(a.scheduled_at);
  // Equal times: one doctor's patients stay together, in the order of their numbers.
  const tie = (a, b) => a.doctor_name.localeCompare(b.doctor_name) || a.queue.number - b.queue.number;
  if (by === 'actual') {
    return [...appointments].sort((a, b) => appointmentTime(a) - appointmentTime(b) || tie(a, b));
  }
  const group = (a) => (a.status === 'in_progress' ? 0 : isClosed(a) ? 3 : a.queue.expected_start ? 1 : 2);
  const turn = (a) => (group(a) === 1 ? Date.parse(a.queue.expected_start) : appointmentTime(a));
  return [...appointments].sort((a, b) =>
    group(a) - group(b) || turn(a) - turn(b) || tie(a, b));
}

/** Rows stay where they are while someone points at them; new ones go last. */
export function holdOrder(appointments, ids) {
  if (!ids) return appointments;
  const at = (a) => (ids.includes(a.id) ? ids.indexOf(a.id) : ids.length);
  return [...appointments].sort((a, b) => at(a) - at(b));
}
