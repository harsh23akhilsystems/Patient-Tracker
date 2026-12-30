import { formatTime } from './format.js';

const MIN = 60000;
const STEPS = [10, 15, 20, 30, 60];
const LOOK_BACK = 60 * MIN;
const LOOK_AHEAD = 4 * 60 * MIN;
export const isClosed = (a) => ['completed', 'no_show'].includes(a.status);

/** One time axis for the whole queue: from now (or the oldest overdue visit) to the last
 *  appointment or arrival. Capped, so one evening visit cannot squash the rest. */
export function buildAxis(appointments, now) {
  const times = appointments.filter((a) => !isClosed(a)).flatMap((a) => [
    Date.parse(a.scheduled_at),
    ...(a.tracking.route ? [Date.parse(a.tracking.route.eta_at)] : []),
  ]);
  const start = Math.max(now - LOOK_BACK, Math.min(now, ...times));
  const end = Math.max(now + 60 * MIN, Math.min(now + LOOK_AHEAD, Math.max(now, ...times) + 5 * MIN));
  const position = (time) => ((time - start) / (end - start)) * 100;

  const step = (STEPS.find((s) => (end - start) / (s * MIN) <= 6) ?? 60) * MIN;
  const nowAt = position(now);
  const ticks = [];
  for (let t = Math.ceil(start / step) * step; t < end; t += step) {
    const at = position(t);
    // Leave room for the "Now" label and the edges.
    if (Math.abs(at - nowAt) > 11 && at < 96) ticks.push({ at, label: formatTime(t).replace(/\s?[AP]M$/i, '') });
  }
  return { nowAt, ticks, position, start, end };
}

export function formatDuration(minutes) {
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

/** Expected arrival compared with the appointment, in words. */
export function gapText(scheduledAt, etaAt) {
  const minutes = Math.round((new Date(etaAt) - new Date(scheduledAt)) / MIN);
  if (minutes === 0) return 'Right on time';
  return `${formatDuration(Math.abs(minutes))} ${minutes > 0 ? 'late' : 'early'}`;
}
