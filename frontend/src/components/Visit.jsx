import { api } from '../api/client.js';
import { useNow } from '../hooks/useNow.js';
import { formatTime } from '../lib/format.js';
import LiveMap from './LiveMap.jsx';
import SharingPanel from './SharingPanel.jsx';
import StatusBadge from './StatusBadge.jsx';

/** One appointment as the patient sees it.
 *  `client` and `onDecline` are given when the patient came from a request link. */
export default function Visit({ appointment, onUpdate, client = api, onDecline }) {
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
          <SharingPanel appointment={appointment} onUpdate={onUpdate} now={now} client={client}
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
