import { formatTime } from '../lib/format.js';
import { formatDuration } from '../lib/timeline.js';

/** Now, expected arrival and appointment on one line, for the patient. */
export default function JourneyRuler({ scheduledAt, etaAt, now }) {
  const slot = Date.parse(scheduledAt);
  const eta = Math.max(now, Date.parse(etaAt));
  const span = Math.max(slot, eta) - now || 1;
  const at = (time) => `${Math.max(0, ((time - now) / span) * 100)}%`;
  const spare = Math.round((slot - eta) / 60000);
  const late = spare < 0;
  return (
    <div className={late ? 'ruler late' : 'ruler'}>
      <div className="ruler-row">
        <strong className="ruler-eta-text">Expected {formatTime(eta)}</strong>
        <strong>Appointment {formatTime(slot)}</strong>
      </div>
      <div className="ruler-line" aria-hidden="true">
        <i className="ruler-travel" style={{ width: at(eta) }} />
        <i className="ruler-slot" style={{ left: at(slot) }} />
        <i className="ruler-eta" style={{ left: at(eta) }} />
      </div>
      <div className="ruler-row ruler-notes">
        <span>Now {formatTime(now)}</span>
        <span>{late ? `${formatDuration(-spare)} late` : `${formatDuration(spare)} to spare`}</span>
      </div>
    </div>
  );
}
