import { useState } from 'react';
import { useAttempt } from '../hooks/useAttempt.js';
import { readDevicePosition } from '../lib/geolocation.js';
import { parsePoint } from '../lib/request.js';
import PickMap from './PickMap.jsx';

const ROUGH_METRES = 100;
const asText = ({ lat, lng }) => `${lat.toFixed(6)}, ${lng.toFixed(6)}`;
const roughly = (metres) => (metres < 1000 ? `${metres} m` : `${Math.round(metres / 1000)} km`);

/** Staff set the point that every distance and ETA is measured to. */
export default function HospitalForm({ hospital, onSave, onClose }) {
  const [name, setName] = useState(hospital.name);
  const [address, setAddress] = useState(hospital.address);
  const [point, setPoint] = useState(`${hospital.lat}, ${hospital.lng}`);
  const [view, setView] = useState({ lat: hospital.lat, lng: hospital.lng, zoom: 16 });
  const [accuracy, setAccuracy] = useState(null);
  const { busy, problem, attempt } = useAttempt();

  const locate = () => attempt(async () => {
    const here = await readDevicePosition();
    const metres = Math.round(here.accuracy_m);
    const rough = metres > ROUGH_METRES;
    // A rough position only shows where to look: it must not replace the hospital's.
    if (!rough) setPoint(asText(here));
    setView({ lat: here.lat, lng: here.lng, zoom: !rough ? 17 : metres > 3000 ? 12 : 15 });
    setAccuracy(metres);
  });

  function choose(text) {
    setPoint(text);
    setAccuracy(null);
  }

  function type(text) {
    choose(text);
    const typed = parsePoint(text);
    if (typed) setView((old) => ({ ...typed, zoom: Math.max(old.zoom, 16) }));
  }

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
        <input value={point} required onChange={(e) => type(e.target.value)} />
      </label>
      <div className="pick-place">
        <p>Click your hospital on the map, or drag the pin.</p>
        <PickMap point={parsePoint(point)} view={view} onPick={(latlng) => choose(asText(latlng))} />
      </div>
      <div className="actions">
        <button type="button" className="button" disabled={busy} onClick={locate}>
          Use my current location
        </button>
        <button className="button primary" disabled={busy}>Save</button>
        <button type="button" className="button quiet" onClick={onClose}>Cancel</button>
      </div>
      {accuracy != null && (
        <p className={accuracy > ROUGH_METRES ? 'note warn' : 'note'} role="status">
          {accuracy > ROUGH_METRES
            ? `This device only knows where it is to within about ${roughly(accuracy)}, so the position was `
              + 'not changed. The map has moved to that area: click your hospital on it.'
            : `Found your position to within about ${accuracy} m.`}
        </p>
      )}
      {problem && <p className="note error" role="alert">{problem}</p>}
    </form>
  );
}
