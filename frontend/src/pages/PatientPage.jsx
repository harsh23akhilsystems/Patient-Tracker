import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';
import JourneyRuler from '../components/JourneyRuler.jsx';
import LiveMap from '../components/LiveMap.jsx';
import StatusBadge from '../components/StatusBadge.jsx';
import TopBar from '../components/TopBar.jsx';
import { TrackingNotes } from '../components/TrackingFacts.jsx';
import { useLocationSharing } from '../hooks/useLocationSharing.js';
import { useNow } from '../hooks/useNow.js';
import { usePolling } from '../hooks/usePolling.js';
import { formatAgo, formatDistance, formatEta, formatTime } from '../lib/format.js';

const POLL_MS = 10000;
const isOpen = (a) => !['completed', 'no_show'].includes(a.status);

export default function PatientPage() {
  const { data, error, replace } = usePolling(api.myAppointments, POLL_MS);
  const onUpdate = useCallback(
    (updated) => replace((list) => list?.map((a) => (a.id === updated.id ? updated : a)) ?? list),
    [replace],
  );
  const appointment = data?.find(isOpen) ?? data?.at(-1);

  return (
    <>
      <TopBar title="Your appointment" />
      <main className={appointment?.tracking.location ? 'patient is-sharing' : 'patient'}>
        {error && <p className="note error" role="alert">{error.message}</p>}
        {!data && !error && <p className="empty">Loading your appointment…</p>}
        {data && !appointment && (
          <p className="empty">You have no appointments today. For the demo, run the seed script again.</p>
        )}
        {appointment && <Visit key={appointment.id} appointment={appointment} onUpdate={onUpdate} />}
      </main>
    </>
  );
}

/** `client` and `onDecline` are given when the patient came from a request link. */
export function Visit({ appointment, onUpdate, client = api, onDecline }) {
  const now = useNow();
  const { hospital, tracking } = appointment;
  const { location, route } = tracking;
  return (
    <>
      <div className="patient-info">
        <section className="visit">
          <p className="visit-time">{formatTime(appointment.scheduled_at)}</p>
          <p><strong>{appointment.doctor_name}</strong>, {appointment.reason}</p>
          <p className="visit-place">{hospital.name}, {hospital.address}</p>
          {!(appointment.status === 'scheduled' && appointment.classification === 'unknown') && (
            <StatusBadge classification={appointment.classification} status={appointment.status} />
          )}
        </section>
        {appointment.status === 'scheduled' ? (
          <Sharing appointment={appointment} onUpdate={onUpdate} now={now} client={client}
            onDecline={onDecline} />
        ) : (
          <p className="note">Location sharing is off. It is only used before you arrive.</p>
        )}
      </div>
      <LiveMap
        hospital={hospital}
        path={route?.path}
        patients={location ? [{
          id: 'me', name: 'You', lat: location.lat, lng: location.lng,
          tone: appointment.classification, stale: tracking.state === 'stale',
          simulated: location.source === 'simulated',
        }] : []}
      />
    </>
  );
}

function Sharing({ appointment, onUpdate, now, client, onDecline }) {
  const [ticked, setTicked] = useState(false);
  // From a link, the Allow button under the same text is the consent.
  const consent = ticked || Boolean(onDecline);
  const [config, setConfig] = useState(null);
  const { phase, mode, problem, start, stop } = useLocationSharing(appointment, onUpdate, client);
  const { tracking, demo_origin: demoOrigin } = appointment;
  const sessionActive = tracking.state !== 'not_sharing';

  useEffect(() => {
    const controller = new AbortController();
    api.config(controller.signal).then(setConfig, () => {});
    return () => controller.abort();
  }, []);

  const problemNote = problem && <p className="note error" role="alert">{problem}</p>;

  if (phase === 'sharing' || (phase === 'idle' && sessionActive)) {
    const paused = phase === 'idle';
    return (
      <section className="sharing" aria-label="Location sharing">
        <h2 className={paused ? 'share-state paused' : 'share-state on'} role="status">
          {paused ? 'Sharing is paused on this page'
            : mode === 'simulated' ? 'Sending a simulated journey'
              : 'Your doctor and hospital staff can see where you are'}
        </h2>
        {problemNote}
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
            <button type="button" className="button primary" onClick={() => start('device')}>
              Resume sharing
            </button>
          )}
          <button type="button" className="button danger" onClick={stop}>Stop sharing</button>
        </div>
        <p className="fine">
          {!paused && 'Keep this page open. Phones pause location when it is closed or locked. '}
          {tracking.expires_at && `Sharing stops by itself at ${formatTime(tracking.expires_at)}.`}
        </p>
      </section>
    );
  }

  const starting = phase === 'starting';
  return (
    <section className="sharing" aria-label="Location sharing">
      <h2>Share your journey</h2>
      <p>
        Your location helps decide the order in which patients are seen. If it shows that you will be
        late, others may go before you. If you do not share, your appointment
        time is used, but you go last once you are more than 5 minutes late and not checked in. While you
        share, your doctor and hospital staff see:
      </p>
      <ul className="shared">
        <li className="shared-place">Your latest position, never your trail</li>
        <li className="shared-road">Road distance to the hospital</li>
        <li className="shared-time">When you are expected to arrive, and if you will be late</li>
      </ul>
      <label className="consent">
        {!onDecline && (
          <input type="checkbox" checked={ticked} onChange={(e) => setTicked(e.target.checked)} />
        )}
        <span>
          {onDecline ? 'By pressing Allow, I agree' : 'I agree'} to share my live location with
          {' '}{appointment.doctor_name} and hospital staff for this visit. It stops when I press Stop, when the hospital checks me in or closes the visit, or after{' '}
          {config?.tracking_max_minutes ?? 120} minutes, and the hospital then deletes my position.
        </span>
      </label>
      <p className="fine">
        To work out your arrival, your position goes to a map routing service (OSRM) without your name.
        The map pictures come from OpenStreetMap.
      </p>
      {problemNote}
      <div className="actions">
        <button type="button" className="button primary" disabled={!consent || starting}
          onClick={() => start('device')}>
          {starting ? 'Finding your position…' : onDecline ? 'Allow' : 'Start sharing'}
        </button>
        {starting && <button type="button" className="button" onClick={stop}>Cancel</button>}
        {onDecline && !starting && (
          <button type="button" className="button" onClick={onDecline}>Don&apos;t allow</button>
        )}
      </div>
      {config?.demo_mode && demoOrigin && !starting && (
        <div className="demo-box">
          <p>Demo only: no GPS needed. Positions are invented and labelled as simulated.</p>
          <button type="button" className="button" disabled={!consent}
            onClick={() => start('simulated')}>
            Simulate a journey
          </button>
        </div>
      )}
    </section>
  );
}
