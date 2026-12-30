import { formatAgo, formatDistance, formatEta, formatTime } from '../lib/format.js';

const Fact = ({ name, children }) => <div><dt>{name}</dt><dd>{children}</dd></div>;

const MISSING = {
  not_sharing: 'Distance and arrival time are not known yet, because this patient is not sharing '
    + 'their location.',
  awaiting_fix: 'The patient has allowed sharing. Distance and arrival time appear with their '
    + 'first position.',
};

/** Distance and arrival time: live, already here, last known, or why there is none. */
export default function TrackingFacts({ tracking, now, status = 'scheduled', arrivedAt }) {
  const { route, location, state } = tracking;
  if (status === 'no_show') return null;
  if (status !== 'scheduled' || (arrivedAt && !route)) {
    return (
      <dl className="facts">
        <Fact name="Arrived at">{arrivedAt ? formatTime(arrivedAt) : 'Not recorded'}</Fact>
        <Fact name="Distance">{status === 'completed' ? 'Visit finished' : 'At the hospital'}</Fact>
      </dl>
    );
  }
  if (!location) return <p className="note">{MISSING[state]}</p>;
  return (
    <>
      <dl className="facts">
        <Fact name="Arrival time">{route ? formatTime(route.eta_at) : 'Not known'}</Fact>
        <Fact name="Time to hospital">{route ? formatEta(route.eta_at, now) : 'Not known'}</Fact>
        {route
          ? <Fact name="Road distance">{formatDistance(route.distance_m)}</Fact>
          : <Fact name={state === 'live' ? 'Straight-line distance' : 'Last known distance'}>
              {formatDistance(tracking.straight_line_m)}
            </Fact>}
        <Fact name="Last update">{formatAgo(location.captured_at, now)}</Fact>
      </dl>
      <TrackingNotes tracking={tracking} now={now} />
    </>
  );
}

/** Honest wording for anything missing, uncertain or invented. */
export function TrackingNotes({ tracking, now }) {
  const { route, location, state } = tracking;
  return (
    <>
      {location?.source === 'simulated' && (
        <p className="note simulated">Simulated position for demonstration. This is not real GPS.</p>
      )}
      {state === 'stale' && (
        <p className="note warn">
          Position is out of date, so no arrival estimate is shown. The map shows the last known place.
        </p>
      )}
      {state === 'live' && tracking.routing_status === 'unavailable' && (
        <p className="note warn">
          {route
            ? `Routing is unavailable. Showing the estimate from ${formatAgo(route.computed_at, now)}.`
            : 'Routing is unavailable, so there is no arrival estimate. The hospital is '
              + `${formatDistance(tracking.straight_line_m)} away in a straight line.`}
        </p>
      )}
      {location?.low_accuracy && (
        <p className="note warn">
          Position is only accurate to about {formatDistance(location.accuracy_m)}.
        </p>
      )}
    </>
  );
}
