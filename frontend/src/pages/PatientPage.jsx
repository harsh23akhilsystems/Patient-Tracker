import { useCallback } from 'react';
import { api } from '../api/client.js';
import TopBar from '../components/TopBar.jsx';
import Visit from '../components/Visit.jsx';
import { usePolling } from '../hooks/usePolling.js';

const POLL_MS = 10000;
const isOpen = (a) => !['completed', 'no_show'].includes(a.status);

export default function PatientPage() {
  const { data, error, replace } = usePolling(api.myAppointments, POLL_MS);
  const onUpdate = useCallback(
    (updated) => replace((list) => list?.map((a) => (a.id === updated.id ? updated : a)) ?? list),
    [replace],
  );
  const appointment = data?.find(isOpen) ?? data?.at(-1);

  return (
    <>
      <TopBar title="Your appointment" />
      <main className={appointment?.tracking.location ? 'patient is-sharing' : 'patient'}>
        {error && <p className="note error" role="alert">{error.message}</p>}
        {!data && !error && <p className="empty">Loading your appointment…</p>}
        {data && !appointment && (
          <p className="empty">You have no appointments today. For the demo, run the seed script again.</p>
        )}
        {appointment && <Visit key={appointment.id} appointment={appointment} onUpdate={onUpdate} />}
      </main>
    </>
  );
}
