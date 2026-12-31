import { useState } from 'react';

/** Nothing is shared before this is answered. */
export default function ConsentForm({
  appointment, config, starting, problem, onStart, onCancel, onDecline,
}) {
  const [ticked, setTicked] = useState(false);
  // From a link, the Allow button under the same text is the consent.
  const consent = ticked || Boolean(onDecline);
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
      {problem && <p className="note error" role="alert">{problem}</p>}
      <div className="actions">
        <button type="button" className="button primary" disabled={!consent || starting}
          onClick={() => onStart('device')}>
          {starting ? 'Finding your position…' : onDecline ? 'Allow' : 'Start sharing'}
        </button>
        {starting && <button type="button" className="button" onClick={onCancel}>Cancel</button>}
        {onDecline && !starting && (
          <button type="button" className="button" onClick={onDecline}>Don&apos;t allow</button>
        )}
      </div>
      {config?.demo_mode && appointment.demo_origin && !starting && (
        <div className="demo-box">
          <p>Demo only: no GPS needed. Positions are invented and labelled as simulated.</p>
          <button type="button" className="button" disabled={!consent}
            onClick={() => onStart('simulated')}>
            Simulate a journey
          </button>
        </div>
      )}
    </section>
  );
}
