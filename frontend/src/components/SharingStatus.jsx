import { formatAgo, formatDistance, formatEta, formatTime } from '../lib/format.js';
import JourneyRuler from './JourneyRuler.jsx';
import { TrackingNotes } from './TrackingFacts.jsx';

/** While sharing: what the hospital sees, and how to stop. `paused` if this page is not sending. */
export default function SharingStatus({ appointment, now, mode, paused, problem, onResume, onStop }) {
  const { tracking } = appointment;
  return (
    <section className="sharing" aria-label="Location sharing">
      <h2 className={paused ? 'share-state paused' : 'share-state on'} role="status">
        {paused ? 'Sharing is paused on this page'
          : mode === 'simulated' ? 'Sending a simulated journey'
            : 'Your doctor and hospital staff can see where you are'}
      </h2>
      {problem && <p className="note error" role="alert">{problem}</p>}
      <div className="arrival">
        <p className="arrival-time">
          {tracking.route ? `${formatEta(tracking.route.eta_at, now)} away` : 'No arrival estimate yet'}
        </p>
        <p>
          {tracking.route && `${formatDistance(tracking.route.distance_m)} by road, `}
          {tracking.location ? `updated ${formatAgo(tracking.location.captured_at, now)}`
            : 'Waiting for your first position'}
        </p>
      </div>
      {tracking.route && (
        <JourneyRuler scheduledAt={appointment.scheduled_at} etaAt={tracking.route.eta_at} now={now} />
      )}
      <TrackingNotes tracking={tracking} now={now} />
      {appointment.classification === 'arrived' && (
        <p className="note">
          You have reached the hospital. Please check in at the front desk so that you keep your
          place. Sharing stops when they check you in.
        </p>
      )}
      <div className="actions">
        {paused && (
          <button type="button" className="button primary" onClick={onResume}>
            Resume sharing
          </button>
        )}
        <button type="button" className="button danger" onClick={onStop}>Stop sharing</button>
      </div>
      <p className="fine">
        {!paused && 'Keep this page open. Phones pause location when it is closed or locked. '}
        {tracking.expires_at && `Sharing stops by itself at ${formatTime(tracking.expires_at)}.`}
      </p>
    </section>
  );
}
