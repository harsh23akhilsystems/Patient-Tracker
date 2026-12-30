import { formatTime } from '../lib/format.js';

/** Marks one patient's OPD visit as completed, or takes that back. */
export default function OpdControl({ appointment, busy, onComplete, onReopen }) {
  const { id, status, completed_at: completedAt, allowed_statuses: allowed } = appointment;
  const done = status === 'completed';
  if (!done && !allowed.includes('completed')) return null;
  function press(event) {
    // The second click of a double-click would land on Undo.
    if (busy || event.detail > 1) return;
    if (done) onReopen(id);
    else onComplete(appointment);
  }
  return (
    <div className="opd" role="group" aria-label={`OPD visit of ${appointment.patient_name}`}>
      {done && <span>{completedAt ? `Completed ${formatTime(completedAt)}` : 'Completed'}</span>}
      {/* One button that is never disabled, so keyboard users keep their place. */}
      <button type="button" className="button" aria-disabled={busy} onClick={press}>
        {done ? 'Undo' : 'Mark OPD completed'}
      </button>
    </div>
  );
}
