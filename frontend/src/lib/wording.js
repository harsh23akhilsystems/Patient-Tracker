/** What the dashboards say about one appointment. The rules themselves are in queue.js. */
import { formatDistance, formatEta, formatMetres, formatTime } from './format.js';
import { isClosed, isWaiting } from './queue.js';
import { formatDuration } from './timeline.js';

const SHARING = {
  not_sharing: 'Not sharing location',
  awaiting_fix: 'Waiting for first position',
  stale: 'Position out of date',
  live: 'Live, no arrival estimate',
};

/** When it is this patient's turn, or why that is unknown. */
export function turnText({ status, queue, doctor_name: doctor }, showDoctor) {
  if (!isWaiting({ status })) return null;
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

/** Whether the patient is in hospital, and if not, how far away. */
export function whereabouts({ status, in_hospital: here, tracking }) {
  if (isClosed({ status })) return { tone: 'unknown', label: status === 'completed' ? 'Visit finished' : 'No-show' };
  if (here) return { tone: 'arrived', label: 'In hospital' };
  if (!tracking.location) return { tone: 'unknown', label: 'Not known', distance: SHARING[tracking.state] };
  return { tone: 'delayed', label: 'Not in hospital', distance: `${formatMetres(tracking.straight_line_m)} away` };
}

/** In time or not, and whether someone should contact the patient: late, and not here yet. */
export function timing({ status, in_hospital: here, queue, tracking }) {
  if (status === 'no_show') return null;
  if (queue.is_late) {
    return {
      tone: 'delayed', label: 'Out of time', detail: `${formatDuration(queue.minutes_late)} late`,
      contact: status === 'scheduled' && !here,
    };
  }
  // Before the appointment, without an arrival or an estimate, nobody can say yet.
  const known = status !== 'scheduled' || here || queue.arrived_at || tracking.route;
  return known ? { tone: 'on_time', label: 'In time' } : { tone: 'unknown', label: 'Not due yet' };
}
