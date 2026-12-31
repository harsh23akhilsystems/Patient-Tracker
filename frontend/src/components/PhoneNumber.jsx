import { useState } from 'react';
import { useAttempt } from '../hooks/useAttempt.js';

/** The patient's mobile number, or the form to enter it. */
export default function PhoneNumber({ phone, editing, onEdit, onSave }) {
  const [draft, setDraft] = useState('');
  const { busy, problem, attempt } = useAttempt();

  const save = (event) => {
    event.preventDefault();
    attempt(() => onSave(draft));
  };

  return (
    <>
      {editing ? (
        <form className="request-phone" onSubmit={save}>
          <label>
            Patient&apos;s mobile number
            <input type="tel" value={draft} onChange={(e) => setDraft(e.target.value)}
              placeholder="10-digit number" required />
          </label>
          <button className="button" disabled={busy}>Save number</button>
        </form>
      ) : (
        <p>
          Mobile: <a href={`tel:${phone}`}>{phone}</a>{' '}
          <button type="button" className="link" onClick={() => { setDraft(phone); onEdit(); }}>
            Change
          </button>
        </p>
      )}
      {problem && <p className="note error" role="alert">{problem}</p>}
    </>
  );
}
