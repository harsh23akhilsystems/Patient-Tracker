import { useState } from 'react';
import { useLocationRequest } from '../hooks/useLocationRequest.js';
import { formatAgo, formatTime } from '../lib/format.js';
import { smsLink, whatsAppLink } from '../lib/request.js';
import PhoneNumber from './PhoneNumber.jsx';

/** Ask a patient to share: mobile number, then a private link sent from the user's own phone or WhatsApp. */
export default function LocationRequest({
  appointment, isNew, hospital, publicUrl, api, onDashboard, now,
}) {
  const { id, phone, invite, tracking } = appointment;
  const [changing, setChanging] = useState(false);
  const request = useLocationRequest({ appointment, isNew, hospital, publicUrl, api });
  const editing = changing || !phone;
  const sharing = tracking.state !== 'not_sharing';

  async function savePhone(number) {
    onDashboard(await api.setPhone(id, number));
    setChanging(false);
    request.forget();
  }

  return (
    <section className="request" aria-label="Location request">
      <PhoneNumber phone={phone} editing={editing} onEdit={() => setChanging(true)} onSave={savePhone} />
      {request.problem && <p className="note error" role="alert">{request.problem}</p>}
      {!editing && !sharing && (
        <>
          {invite && <InviteNews invite={invite} now={now} />}
          {!request.reachable ? <SharingIsOff request={request} />
            : request.ready ? <ReadyLink request={request} /> : <SendChoices request={request} />}
        </>
      )}
      {sharing && tracking.started_at && (
        <p className="fine">The patient allowed tracking at {formatTime(tracking.started_at)}.</p>
      )}
    </section>
  );
}

function InviteNews({ invite, now }) {
  return (
    <p className={invite.declined ? 'note warn' : 'note'} role="status">
      {invite.declined ? 'The patient chose not to share their location.'
        : `Link created ${formatAgo(invite.created_at, now)}. The patient has not allowed it yet.`}
    </p>
  );
}

function SharingIsOff({ request: { ready, busy, create } }) {
  return (
    <>
      <div className="note warn">
        <p><strong>Phone sharing is off, so no link can be sent yet.</strong> To turn it on, in VS Code:</p>
        <ol>
          <li>Terminal, Run Task, <strong>Share with phones</strong>. Leave it running.</li>
          <li>If it reports easy passwords, run the task <strong>Change password</strong> first.</li>
        </ol>
        <p>This turns into a Send on WhatsApp button by itself.</p>
      </div>
      <div className="actions">
        {ready ? (
          <a className="button" href={ready.link} target="_blank" rel="noreferrer">Try it on this computer</a>
        ) : (
          <button type="button" className="button" disabled={busy} onClick={create}>Create a test link</button>
        )}
      </div>
    </>
  );
}

function SendChoices({ request: { busy, sendOnWhatsApp, create } }) {
  return (
    <div className="actions">
      <button type="button" className="button whatsapp" disabled={busy} onClick={sendOnWhatsApp}>
        Send on WhatsApp
      </button>
      <button type="button" className="button" disabled={busy} onClick={create}>Other ways</button>
    </div>
  );
}

function ReadyLink({ request: { ready, opened, copied, markOpened, copy } }) {
  return (
    <>
      <p className="fine">
        {opened ? 'Press send in WhatsApp.' : 'The link is ready to send.'}{' '}
        Tracking starts when the patient presses Allow.
      </p>
      <p className="request-link">{ready.link}</p>
      <div className="actions">
        <a className="button whatsapp" href={whatsAppLink(ready.phone, ready.message)}
          target="_blank" rel="noreferrer" onClick={markOpened}>
          {opened ? 'Open WhatsApp' : 'Send on WhatsApp'}
        </a>
        <a className="button" href={smsLink(ready.phone, ready.message)}>Send by SMS</a>
        <button type="button" className="button" onClick={copy}>{copied ? 'Copied' : 'Copy message'}</button>
      </div>
    </>
  );
}
