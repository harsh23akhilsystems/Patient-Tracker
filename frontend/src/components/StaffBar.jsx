import { matches } from '../lib/queue.js';
import { formatDuration } from '../lib/timeline.js';

/** Who is late, and the doctor filter, for the front desk. */
export default function StaffBar({ appointments, doctors, doctor, onFilter, onEditHospital }) {
  const late = appointments.filter(matches('late'));
  const named = late.slice(0, 3)
    .map((a) => `${a.patient_name} (${formatDuration(a.queue.minutes_late)})`);
  const more = late.length > 3 ? ` and ${late.length - 3} more` : '';
  const tracked = appointments.filter((a) => a.tracking.state === 'live').length;
  return (
    <section className={late.length ? 'advice staff-bar advice-see_next' : 'advice staff-bar'}
      aria-label="Arrivals summary">
      <div>
        <p>
          {late.length
            ? `${late.length} late: ${named.join(', ')}${more}`
            : 'No waiting patient is late.'}
        </p>
        <small>{tracked} of {appointments.length} patients sharing a live location.</small>
      </div>
      <div className="staff-filter">
        <button type="button" className="button" onClick={onEditHospital}>Hospital location</button>
        <label htmlFor="doctor-filter">Doctor</label>
        <select id="doctor-filter" value={doctor} onChange={(e) => onFilter(e.target.value)}>
          <option value="">All doctors</option>
          {doctors.map((name) => <option key={name}>{name}</option>)}
        </select>
      </div>
    </section>
  );
}
