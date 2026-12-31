import { timing } from '../lib/wording.js';
import { lateMessage, whatsAppLink } from '../lib/request.js';

/** In time or out of time; whoever is late and not here yet can be contacted from here. */
export default function Timing({ appointment, hospital, onSelect }) {
  const state = timing(appointment);
  if (!state) return '–';
  const { id, patient_name: name, phone } = appointment;
  return (
    <div className="timing">
      <span className={`badge tone-${state.tone}`}>{state.label}</span>
      {state.detail && <span className="late-text">{state.detail}</span>}
      {state.contact && (phone ? (
        <>
          <a href={`tel:${phone}`} aria-label={`Call ${name}`}>{phone}</a>
          <a className="button whatsapp" target="_blank" rel="noreferrer"
            href={whatsAppLink(phone, lateMessage(appointment, hospital))}
            aria-label={`Contact ${name} on WhatsApp`}>
            WhatsApp
          </a>
        </>
      ) : (
        <button type="button" className="link" onClick={() => onSelect(id)}
          aria-label={`Add a number to contact ${name}`}>
          Add number to contact
        </button>
      ))}
    </div>
  );
}
