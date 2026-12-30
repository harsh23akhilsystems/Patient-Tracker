import { formatEta } from './format.js';

/** What the map needs to know about an appointment that has a position. */
export function mapPatient({ id, patient_name: name, tracking, assessment }, now) {
  const { location, route, state } = tracking;
  return {
    id,
    name,
    tag: `${name.split(' ')[0]}, ${route ? formatEta(route.eta_at, now) : 'no ETA'}`,
    lat: location.lat,
    lng: location.lng,
    tone: assessment?.classification ?? 'unknown',
    stale: state === 'stale',
    simulated: location.source === 'simulated',
  };
}
