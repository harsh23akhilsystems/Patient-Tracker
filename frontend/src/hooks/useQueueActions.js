import { useState } from 'react';
import { formatTime } from '../lib/format.js';

/** Changes to visits. Each one shows the dashboard the server answers with, or why it failed. */
export function useQueueActions(api, onDashboard) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);

  async function act(request) {
    setBusy(true);
    setProblem(null);
    try {
      onDashboard(await request());
    } catch (error) {
      setProblem(error.message);
    } finally {
      setBusy(false);
    }
  }

  function changeStatus({ id, status: from, queue }, to) {
    const erasesArrival = from === 'checked_in' && to === 'scheduled' && queue.arrived_at;
    if (erasesArrival && !window.confirm(
      `This erases the arrival time ${formatTime(queue.arrived_at)}. Undo the check-in?`)) return;
    act(() => api.changeStatus(id, to));
  }

  function complete({ id, patient_name: name, tracking }) {
    // Completing ends location sharing, and undoing it cannot turn sharing back on.
    if (tracking.state !== 'not_sharing' && !window.confirm(
      `${name} is still sharing their location. Mark the OPD as completed and stop tracking? `
      + 'If you undo this later, the patient must allow sharing again.')) return;
    act(() => api.changeStatus(id, 'completed'));
  }

  return {
    busy,
    problem,
    dismissProblem: () => setProblem(null),
    changeStatus,
    complete,
    reopen: (id) => act(() => api.reopen(id)),
    remove: (ids) => act(() => api.deleteAppointments(ids)),
  };
}
