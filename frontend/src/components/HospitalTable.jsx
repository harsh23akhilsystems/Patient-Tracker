import { formatAgo, formatTime } from '../lib/format.js';
import { isClosed } from '../lib/queue.js';
import { whereabouts } from '../lib/wording.js';
import { PickBox } from './SelectionBar.jsx';
import Timing from './Timing.jsx';

/** Who is in hospital, how far away everyone else is, and who is out of time. */
export default function HospitalTable({
  appointments, hospital, radius, showDoctor, onSelect, now, marked, onToggle,
}) {
  return (
    <div className="where">
      <p className="fine">
        In hospital means checked in, or within {radius} m of the hospital. Distances are in a straight line.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col"><span className="sr-only">Select</span></th>
            <th scope="col">Patient</th>
            <th scope="col" className="where-wide">Appointment</th>
            <th scope="col">Status</th>
            <th scope="col">Distance</th>
            <th scope="col" className="where-wide">Timing</th>
          </tr>
        </thead>
        <tbody>
          {appointments.map((a) => {
            const { tone, label, distance } = whereabouts(a);
            const { location } = a.tracking;
            return (
              <tr key={a.id} className={isClosed(a) ? 'closed' : undefined}>
                <td><PickBox appointment={a} marked={marked} onToggle={onToggle} /></td>
                <th scope="row">
                  <button type="button" id={`row-${a.id}`} className="where-name" onClick={() => onSelect(a.id)}>
                    {a.patient_name}
                  </button>
                  {showDoctor && <span>{a.doctor_name}</span>}
                  <span className="where-narrow">{formatTime(a.scheduled_at)}</span>
                  <div className="where-narrow">
                    <Timing appointment={a} hospital={hospital} onSelect={onSelect} />
                  </div>
                </th>
                <td className="where-wide">{formatTime(a.scheduled_at)}</td>
                <td><span className={`badge tone-${tone}`}>{label}</span></td>
                <td>
                  <span className={location ? 'where-distance' : undefined}>{distance ?? '–'}</span>
                  {location && <span className="where-age">{formatAgo(location.captured_at, now)}</span>}
                  {location?.source === 'simulated' && <em className="sim-tag">Simulated</em>}
                </td>
                <td className="where-wide">
                  <Timing appointment={a} hospital={hospital} onSelect={onSelect} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
