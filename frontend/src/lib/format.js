export const CLASSIFICATION = {
  on_time: 'On time',
  arriving_soon: 'Arriving soon',
  delayed: 'Late',
  arrived: 'In hospital',
  unknown: 'No live ETA',
};

export const STATUS = {
  scheduled: 'Scheduled',
  checked_in: 'Checked in',
  in_progress: 'In consultation',
  completed: 'OPD completed',
  no_show: 'No-show',
};

export const formatTime = (iso) =>
  new Date(iso).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });

/** Local time in the form a datetime-local input needs: 2030-01-31T09:05 */
export function localInputValue(ms) {
  const d = new Date(ms);
  return new Date(ms - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

export function formatDistance(metres) {
  if (metres == null) return '–';
  return metres < 1000 ? `${Math.round(metres / 10) * 10} m` : `${(metres / 1000).toFixed(1)} km`;
}

/** To the metre when near, because "in hospital" is decided in metres. Rounded up, so that
 *  50 m is never shown for someone just outside it. */
export function formatMetres(metres) {
  return metres < 1000 ? `${Math.ceil(metres)} m` : formatDistance(metres);
}

export function minutesUntil(iso, now) {
  return Math.max(0, Math.round((new Date(iso) - now) / 60000));
}

export function formatEta(iso, now) {
  const minutes = minutesUntil(iso, now);
  if (minutes < 1) return 'under 1 min';
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

export function formatAgo(iso, now) {
  const seconds = Math.max(0, Math.round((now - new Date(iso)) / 1000));
  if (seconds < 5) return 'just now';
  if (seconds < 60) return `${seconds} s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  return `${Math.floor(seconds / 3600)} h ago`;
}

export const initials = (name) =>
  name
    .replace(/[^\p{L}\s]/gu, '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('');
