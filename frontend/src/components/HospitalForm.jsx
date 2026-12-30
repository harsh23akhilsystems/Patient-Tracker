import { useState } from 'react';
import { readDevicePosition } from '../lib/geolocation.js';
import { parsePoint } from '../lib/request.js';

const ROUGH_METRES = 100;

/** Staff set the point that every distance and ETA is measured to. */
export default function HospitalForm({ hospital, onSave, onClose }) {
  const [name, setName] = useState(hospital.name);
  const [address, setAddress] = useState(hospital.address);
  const [point, setPoint] = useState(`${hospital.lat}, ${hospital.lng}`);
  const [accuracy, setAccuracy] = useState(null);
  const [problem, setProblem] = useState(null);
  const [busy, setBusy] = useState(false);

  async function attempt(action) {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (error) {
      setProblem(error.message);
    } finally {
      setBusy(false);
    }
  }

  const locate = () => attempt(async () => {
    const here = await readDevicePosition();
    setPoint(`${here.lat.toFixed(6)}, ${here.lng.toFixed(6)}`);
    setAccuracy(Math.round(here.accuracy_m));
  });

  const save = (event) => {
    event.preventDefault();
    attempt(async () => {
      const parsed = parsePoint(point);
      if (!parsed) throw new Error('Type the position as latitude, longitude, such as 28.6304, 77.2177.');
      await onSave({ name: name.trim(), address: address.trim(), ...parsed });
      onClose();
    });
  };

  return (
    <form className="panel-form" aria-label="Hospital location" onSubmit={save}>
      <label>Hospital name
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} required />
      </label>
      <label>Address
        <input value={address} onChange={(e) => setAddress(e.target.value)} maxLength={300} required />
      </label>
      <label>Position (latitude, longitude)
        <input value={point} required
          onChange={(e) => { setPoint(e.target.value); setAccuracy(null); }} />
      </label>
      <div className="actions">
        <button type="button" className="button" disabled={busy} onClick={locate}>
          Use my current location
        </button>
        <button className="button primary" disabled={busy}>Save</button>
        <button type="button" className="button quiet" onClick={onClose}>Cancel</button>
      </div>
      {accuracy != null && (
        <p className={accuracy > ROUGH_METRES ? 'note warn' : 'note'} role="status">
          Found your position to within about {accuracy} m.
          {accuracy > ROUGH_METRES && ' That is too rough. Copy the exact coordinates from a map instead.'}
        </p>
      )}
      {problem && <p className="note error" role="alert">{problem}</p>}
    </form>
  );
}
