import { formatTime } from '../lib/format.js';
import { isClosed } from '../lib/queue.js';
import { journeySummary, turnText } from '../lib/wording.js';
import LateText from './LateText.jsx';
import QueueNumbers from './QueueNumbers.jsx';
import { PickBox } from './SelectionBar.jsx';
import StatusBadge from './StatusBadge.jsx';

/** Compact queue shown beside an open patient. */
export default function QueueList({
  appointments, selectedId, suggestedId, showDoctor, onSelect, now, marked, onToggle,
}) {
  return (
    <ul className="queue">
      {appointments.map((a) => (
        <li key={a.id} className="pick-row">
          <PickBox appointment={a} marked={marked} onToggle={onToggle} />
          <button type="button" id={`row-${a.id}`} aria-pressed={a.id === selectedId}
            className={isClosed(a) ? 'queue-row closed' : 'queue-row'} onClick={() => onSelect(a.id)}>
            <span className="board-when">
              <time dateTime={a.scheduled_at}>{formatTime(a.scheduled_at)}</time>
              <QueueNumbers queue={a.queue} />
            </span>
            <span className="queue-main">
              <strong>{a.patient_name}</strong>
              <span>{journeySummary(a, now) ?? a.reason}</span>
              <LateText appointment={a} />
              {turnText(a) && <span>{turnText(a)}</span>}
              {showDoctor && <span>{a.doctor_name}</span>}
              {a.tracking.location?.source === 'simulated' && <em className="sim-tag">Simulated</em>}
              {a.id === suggestedId && <em className="next-tag">Suggested next</em>}
            </span>
            <StatusBadge classification={a.assessment?.classification} status={a.status} />
          </button>
        </li>
      ))}
    </ul>
  );
}
