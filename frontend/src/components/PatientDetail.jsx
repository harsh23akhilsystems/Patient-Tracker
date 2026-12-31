import { useEffect, useRef } from 'react';
import { formatTime } from '../lib/format.js';
import { lateText, turnText } from '../lib/wording.js';
import LocationRequest from './LocationRequest.jsx';
import OpdControl from './OpdControl.jsx';
import StatusBadge from './StatusBadge.jsx';
import TrackingFacts from './TrackingFacts.jsx';

const ACTIONS = [
  ['checked_in', 'Check in'],
  ['in_progress', 'Start consultation'],
  ['no_show', 'Mark no-show'],
  ['scheduled', 'Undo check-in'],
];

export default function PatientDetail({
  appointment, isNew, hospital, publicUrl, api, actions, onDashboard, now, onDelete, onClose, showDoctor,
}) {
  const { assessment, queue, tracking } = appointment;
  const moved = queue.new_number != null && queue.new_number !== queue.number;
  const section = useRef();
  const title = useRef();
  // On a phone the list may be scrolled well past the details.
  useEffect(() => {
    // Braces matter: newer browsers return a promise, which React would take for a cleanup.
    section.current.scrollIntoView({ block: 'nearest' });
    title.current.focus({ preventScroll: true }); // the row that was pressed is gone
  }, [appointment.id]);
  return (
    <section ref={section} className="detail" aria-label={`Details for ${appointment.patient_name}`}>
      <button type="button" className="back" onClick={onClose}>Back to all arrivals</button>
      <div className="detail-head">
        <div>
          <h2 ref={title} tabIndex={-1}>{appointment.patient_name}</h2>
          <p>{formatTime(appointment.scheduled_at)}, {appointment.reason}</p>
          {showDoctor && <p>{appointment.doctor_name}</p>}
        </div>
        <StatusBadge classification={assessment?.classification} status={appointment.status} />
      </div>
      <div className="place">
        <p><span>Actual no.</span> <strong>{queue.number}</strong></p>
        {queue.new_number != null && (
          <p className={moved ? 'moved' : undefined}><span>New no.</span> <strong>{queue.new_number}</strong></p>
        )}
        <p className="place-text">
          {[lateText(appointment), turnText(appointment)].filter(Boolean)
            .map((text) => <span key={text}>{text}</span>)}
        </p>
      </div>
      <TrackingFacts tracking={tracking} now={now} status={appointment.status}
        arrivedAt={queue.arrived_at} />
      {appointment.status === 'scheduled' && (
        <LocationRequest key={appointment.id} appointment={appointment} isNew={isNew} hospital={hospital}
          publicUrl={publicUrl} api={api} onDashboard={onDashboard} now={now} />
      )}
      <div className="actions">
        {ACTIONS.filter(([status]) => appointment.allowed_statuses.includes(status)).map(
          ([status, label], index) => (
            <button key={status} type="button" disabled={actions.busy}
              className={index === 0 && status !== 'no_show' ? 'button primary' : 'button'}
              onClick={() => actions.changeStatus(appointment, status)}>
              {status === 'scheduled' && appointment.status === 'no_show' ? 'Back to scheduled' : label}
            </button>
          ),
        )}
        <OpdControl appointment={appointment} busy={actions.busy} onComplete={actions.complete}
          onReopen={actions.reopen} />
        <button type="button" className="button danger" disabled={actions.busy} onClick={onDelete}>
          Delete patient
        </button>
      </div>
    </section>
  );
}
