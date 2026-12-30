import { useState } from 'react';
import { queueApi, setHospital } from '../api/client.js';
import AddPatientForm from '../components/AddPatientForm.jsx';
import HospitalForm from '../components/HospitalForm.jsx';
import LiveMap from '../components/LiveMap.jsx';
import QueueSide from '../components/QueueSide.jsx';
import StaffBar from '../components/StaffBar.jsx';
import TopBar from '../components/TopBar.jsx';
import { useNow } from '../hooks/useNow.js';
import { usePolling } from '../hooks/usePolling.js';
import { useQueueActions } from '../hooks/useQueueActions.js';
import { useQueueView } from '../hooks/useQueueView.js';
import { formatAgo } from '../lib/format.js';
import { mapPatient } from '../lib/mapPatient.js';

const POLL_MS = 5000;

/** Live queue. Doctors see their own patients; staff see every doctor's at their hospital. */
export default function ArrivalsPage({ role }) {
  const api = queueApi[role];
  const isStaff = role === 'staff';
  const { data, error, replace } = usePolling(api.dashboard, POLL_MS);
  const now = useNow();
  const view = useQueueView(data?.appointments ?? []);
  const actions = useQueueActions(api, replace);
  const [panel, setPanel] = useState(null); // 'hospital' | 'patient'
  const closePanel = () => setPanel(null);

  function showAdded({ appointment_id: id, dashboard }) {
    replace(dashboard);
    view.revealAdded(id); // opens the details, where the link to send is prepared
  }

  return (
    <div className="doctor">
      <TopBar title="Today's arrivals">
        {data && (
          <>
            <button type="button" className="button primary" onClick={() => setPanel('patient')}>
              Add patient
            </button>
            <span className={error ? 'sync lost' : 'sync'}>
              {error ? 'Connection lost, data from ' : 'Updated '}
              {formatAgo(data.generated_at, now)}
            </span>
          </>
        )}
      </TopBar>
      {(error || actions.problem) && (
        <div className="note error page-note" role="alert">
          <p>{actions.problem ?? error.message}</p>
          {actions.problem && (
            <button type="button" className="link" onClick={actions.dismissProblem}>Dismiss</button>
          )}
        </div>
      )}
      {!data && !error && <p className="empty">Loading the queue…</p>}
      {data && (
        <>
          {data.advice && (
            <section className={`advice advice-${data.advice.action}`} aria-label="Queue suggestion">
              <p>{data.advice.message}</p>
              <small>Suggestion from fixed timing rules. The decision is yours.</small>
            </section>
          )}
          {isStaff && (
            <StaffBar appointments={view.everyone} doctors={view.doctors} doctor={view.doctor}
              onFilter={view.filterByDoctor} onEditHospital={() => setPanel('hospital')} />
          )}
          {panel === 'patient' && (
            <AddPatientForm api={api} onAdded={showAdded} onClose={closePanel} />
          )}
          {panel === 'hospital' && (
            <HospitalForm hospital={data.hospital} onClose={closePanel}
              onSave={async (details) => replace(await setHospital(details))} />
          )}
          <main className={view.selected ? 'doctor-grid has-detail' : 'doctor-grid'}>
            <div className="doctor-side">
              <QueueSide view={view} actions={actions} data={data} api={api} onDashboard={replace}
                now={now} showDoctor={isStaff} />
            </div>
            <LiveMap hospital={data.hospital} selectedId={view.selected?.id}
              patients={view.visible.filter((a) => a.tracking.location).map((a) => mapPatient(a, now))}
              path={view.selected?.tracking.route?.path} onSelect={view.select} />
          </main>
        </>
      )}
    </div>
  );
}
