import { formatDistance, formatEta, formatTime } from './format.js';
import { formatDuration, isClosed } from './timeline.js';

export { isClosed };

const SHARING = {
  not_sharing: 'Not sharing location',
  awaiting_fix: 'Waiting for first position',
  stale: 'Position out of date',
  live: 'Live, no arrival estimate',
};

const waiting = (a) => ['scheduled', 'checked_in'].includes(a.status);
const isHere = (a) => a.status === 'checked_in'
  || (a.status === 'scheduled' && a.assessment?.classification === 'arrived');

/** One patient can be in several: someone on the way may also be late. */
export const FILTERS = [
  ['all', 'All', () => true],
  ['late', 'Late', (a) => waiting(a) && a.queue.is_late],
  ['on_the_way', 'On the way', (a) => a.status === 'scheduled' && a.tracking.state === 'live' && !isHere(a)],
  ['here', 'Here', isHere],
  ['in_progress', 'In consultation', (a) => a.status === 'in_progress'],
  ['no_location', 'No live location', (a) => a.status === 'scheduled' && a.tracking.state !== 'live'],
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

/** When it is this patient's turn, or why that is unknown. */
export function turnText({ status, queue, doctor_name: doctor }, showDoctor) {
  if (!waiting({ status })) return null;
  if (!queue.expected_start) return 'No arrival news, placed last';
  const ahead = queue.ahead === 0 ? `next${showDoctor ? ` for ${doctor}` : ''}` : `${queue.ahead} ahead`;
  return `Turn about ${formatTime(queue.expected_start)}, ${ahead}`;
}

/** Lateness that the badge and the timeline do not already show. */
export function lateText({ status, queue, tracking }) {
  if (status === 'no_show') return null;
  const late = queue.is_late ? `${formatDuration(queue.minutes_late)} late` : null;
  if (queue.arrived_at) return `Arrived ${formatTime(queue.arrived_at)}${late ? `, ${late}` : ''}`;
  if (!late) return null;
  if (tracking.route) return `Will be ${late}`;
  return queue.expected_start ? `Last estimate: ${late}` : `${late}, no news`;
}

/** Where the patient is and how long they need, or why that is unknown. */
export function journeySummary({ status, tracking }, now) {
  if (status !== 'scheduled') return null;
  if (tracking.route) {
    return `${formatDistance(tracking.route.distance_m)}, ${formatEta(tracking.route.eta_at, now)} away`;
  }
  return SHARING[tracking.state];
}
