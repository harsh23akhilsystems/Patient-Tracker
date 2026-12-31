import { formatTime } from '../lib/format.js';
import { isClosed } from '../lib/queue.js';
import { journeySummary, turnText } from '../lib/wording.js';
import { buildAxis, gapText } from '../lib/timeline.js';
import LateText from './LateText.jsx';
import OpdControl from './OpdControl.jsx';
import QueueNumbers from './QueueNumbers.jsx';
import { PickBox } from './SelectionBar.jsx';
import StatusBadge from './StatusBadge.jsx';

const pct = (value) => `${Math.min(100, Math.max(0, value))}%`;

/** The queue on a shared time axis: appointment against expected arrival. */
export default function ArrivalsBoard({
  appointments, suggestedId, showDoctor, onSelect, now, marked, onToggle, actions,
}) {
  const axis = buildAxis(appointments, now);
  return (
    <div className="board">
      <div className="board-head" aria-hidden="true">
        <div className="legend">
          <span className="legend-slot">Appointment</span>
          <span className="legend-eta">Expected arrival</span>
        </div>
        <div className="axis">
          <span className="axis-now" style={{ left: pct(axis.nowAt) }}>Now</span>
          {axis.ticks.map((t) => <span key={t.at} style={{ left: pct(t.at) }}>{t.label}</span>)}
        </div>
      </div>
      <ul className="board-rows">
        {appointments.map((a) => (
          <li key={a.id} className="pick-row">
            <PickBox appointment={a} marked={marked} onToggle={onToggle} />
            <button type="button" id={`row-${a.id}`} onClick={() => onSelect(a.id)}
              className={['board-row', isClosed(a) && 'closed', a.id === suggestedId && 'suggested']
                .filter(Boolean).join(' ')}>
              <span className="board-when">
                <time dateTime={a.scheduled_at}>{formatTime(a.scheduled_at)}</time>
                <QueueNumbers queue={a.queue} />
              </span>
              <span className="board-patient">
                <strong>{a.patient_name}</strong>
                <span className="board-reason">{showDoctor ? `${a.doctor_name}, ${a.reason}` : a.reason}</span>
                {a.status === 'scheduled' && (
                  <span className="board-journey">{journeySummary(a, now)}</span>
                )}
                <LateText appointment={a} />
                {turnText(a) && <span className="board-turn">{turnText(a, showDoctor)}</span>}
                <span className="board-tags">
                  <StatusBadge classification={a.assessment?.classification} status={a.status} />
                  {a.tracking.location?.source === 'simulated' && <em className="sim-tag">Simulated</em>}
                  {a.id === suggestedId && <em className="next-tag">Suggested next</em>}
                </span>
              </span>
              <Track appointment={a} axis={axis} />
            </button>
            <OpdControl appointment={a} busy={actions.busy} onComplete={actions.complete}
              onReopen={actions.reopen} />
          </li>
        ))}
      </ul>
    </div>
  );
}

function Track({ appointment, axis }) {
  const { assessment, scheduled_at: scheduledAt, status, tracking } = appointment;
  const slot = Date.parse(scheduledAt);
  const eta = status === 'scheduled' && tracking.route ? Date.parse(tracking.route.eta_at) : null;
  const from = axis.position(eta == null ? slot : Math.min(slot, eta));
  const to = axis.position(eta == null ? slot : Math.max(slot, eta));
  const visible = (t) => t >= axis.start && t <= axis.end;
  return (
    <span className={`track tone-${assessment?.classification ?? 'unknown'}`}>
      <i className="track-line track-now" style={{ left: pct(axis.nowAt) }} />
      {axis.ticks.map((t) => <i key={t.at} className="track-line" style={{ left: pct(t.at) }} />)}
      {!isClosed(appointment) && (
        <>
          {eta != null && (
            <>
              <i className={eta > slot ? 'track-gap late' : 'track-gap'}
                style={{ left: pct(from), right: `calc(100% - ${pct(to)})` }} />
              <i className="track-eta" style={{ left: pct(axis.position(eta)) }} />
              <span className={from > 65 ? 'track-label from-right' : 'track-label'}
                style={from > 65 ? { right: `calc(100% - ${pct(to)})` } : { left: pct(from) }}>
                {gapText(scheduledAt, tracking.route.eta_at)}
              </span>
            </>
          )}
          {visible(slot)
            ? <i className="track-slot" style={{ left: pct(axis.position(slot)) }} />
            : <span className="track-outside">{slot > axis.end ? 'Later today' : 'Overdue'}</span>}
        </>
      )}
    </span>
  );
}
