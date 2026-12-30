/** Tick patients, then delete them. Deleting always asks first. */
export default function SelectionBar({
  appointments, everyone, marked, confirming, busy, onMark, onAsk, onDelete, onCancel,
}) {
  if (confirming.length) {
    const names = confirming.map((a) => a.patient_name);
    const who = names.length > 3 ? `${names.length} patients` : names.join(', ');
    return (
      <div className="selection confirm" role="alertdialog" aria-label="Confirm delete">
        <p>
          <strong>Delete {who}?</strong> This removes the appointment, stops location sharing and
          erases the patient&apos;s name and number if they have no other appointment. It cannot be undone.
        </p>
        <div className="actions">
          <button type="button" className="button danger" disabled={busy} onClick={onDelete}>
            {busy ? 'Deleting…' : 'Yes, delete'}
          </button>
          <button type="button" className="button" disabled={busy} autoFocus onClick={onCancel}>Keep</button>
        </div>
      </div>
    );
  }
  const all = appointments.length > 0 && marked.length === appointments.length;
  return (
    <div className="selection">
      <label className="pick-all">
        <input type="checkbox" checked={all}
          ref={(box) => { if (box) box.indeterminate = marked.length > 0 && !all; }}
          onChange={() => onMark(all ? [] : appointments.map((a) => a.id))} />
        {marked.length ? `${marked.length} selected` : 'Select all'}
      </label>
      <span className="opd-count" aria-live="polite">
        OPD completed: {everyone.filter((a) => a.status === 'completed').length} of {everyone.length}
      </span>
      {marked.length > 0 && (
        <button type="button" className="button danger" onClick={() => onAsk(marked)}>
          Delete selected
        </button>
      )}
    </div>
  );
}

export function PickBox({ appointment, marked, onToggle }) {
  return (
    <label className="pick">
      <input type="checkbox" aria-label={`Select ${appointment.patient_name}`}
        checked={marked.includes(appointment.id)} onChange={() => onToggle(appointment.id)} />
    </label>
  );
}
