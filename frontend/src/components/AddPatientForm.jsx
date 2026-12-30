import { useEffect, useState } from 'react';
import { localInputValue } from '../lib/format.js';

const MINUTE = 60000;
const BOARD_HOURS = 18;

/** Adds a patient and their appointment. No password: they use a location request link. */
export default function AddPatientForm({ api, onAdded, onClose }) {
  const [options, setOptions] = useState(null);
  const [form, setForm] = useState(() => ({
    name: '', phone: '', doctor_id: '', reason: '', demo_area: '',
    at: localInputValue(Date.now() + 60 * MINUTE),
  }));
  const [problem, setProblem] = useState(null);
  const [later, setLater] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    api.patientOptions(controller.signal).then(setOptions, (error) => {
      if (!controller.signal.aborted) setProblem(error.message);
    });
    return () => controller.abort();
  }, [api]);

  const field = (key) => ({
    value: form[key],
    onChange: (event) => setForm((old) => ({ ...old, [key]: event.target.value })),
  });
  const onlyDoctor = options?.doctors.length === 1 ? options.doctors[0].id : null;

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      const { at, demo_area: area, ...rest } = form;
      const added = await api.addPatient({
        ...rest,
        doctor_id: onlyDoctor ?? form.doctor_id,
        scheduled_at: new Date(at).toISOString(),
        demo_area: area || null,
      });
      onAdded(added);
      if (added.dashboard.appointments.some((a) => a.id === added.appointment_id)) onClose();
      else setLater(form.name.trim());
    } catch (error) {
      setProblem(error.message);
    } finally {
      setBusy(false);
    }
  }

  if (later) {
    return (
      <div className="panel-form">
        <p className="note" role="status">
          {later} was added. The appointment appears here {BOARD_HOURS} hours before it starts.
        </p>
        <div className="actions">
          <button type="button" className="button" onClick={onClose}>Close</button>
        </div>
      </div>
    );
  }

  return (
    <form className="panel-form" aria-label="Add patient" onSubmit={save}>
      <label>Patient&apos;s full name
        <input {...field('name')} maxLength={120} autoComplete="off" required autoFocus />
      </label>
      <label>Mobile number
        <input type="tel" {...field('phone')} placeholder="10-digit number" autoComplete="off" required />
      </label>
      {options && !onlyDoctor && (
        <label>Doctor
          <select {...field('doctor_id')} required>
            <option value="">Choose a doctor</option>
            {options.doctors.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
      )}
      <label>Appointment time
        <input type="datetime-local" {...field('at')} required />
      </label>
      <label>Reason (optional)
        <input {...field('reason')} placeholder="Consultation" maxLength={200} autoComplete="off" />
      </label>
      {options?.demo_areas.length > 0 && (
        <label>Demo start area (optional)
          <select {...field('demo_area')}>
            <option value="">None, use the phone&apos;s real location</option>
            {options.demo_areas.map((area) => <option key={area}>{area}</option>)}
          </select>
        </label>
      )}
      <div className="actions">
        <button className="button primary" disabled={busy || !options}>
          {busy ? 'Adding…' : 'Add patient'}
        </button>
        <button type="button" className="button quiet" onClick={onClose}>Cancel</button>
      </div>
      {problem && <p className="note error" role="alert">{problem}</p>}
    </form>
  );
}
