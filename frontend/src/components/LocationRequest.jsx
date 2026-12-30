import { useEffect, useRef, useState } from 'react';
import { formatAgo, formatTime } from '../lib/format.js';
import { isLocalOnly, requestMessage, smsLink, visitLink, whatsAppLink } from '../lib/request.js';

/** Ask a patient to share: mobile number, then a private link sent from the user's own phone or WhatsApp.
 *  For a patient who was just added (`isNew`) the link is created without being asked for. */
export default function LocationRequest({
  appointment, isNew, hospital, publicUrl, api, onDashboard, now,
}) {
  const { id, phone, invite, tracking } = appointment;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const [request, setRequest] = useState(null);
  const [opened, setOpened] = useState(false); // WhatsApp, with the current link
  const [copied, setCopied] = useState(false);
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

  const savePhone = (event) => {
    event.preventDefault();
    attempt(async () => {
      onDashboard(await api.setPhone(id, draft));
      setEditing(false);
      setRequest(null);
    });
  };

  // Built when shown, so it follows the public address if that changes.
  const linkFor = (token) => visitLink(token, publicUrl);
  const messageFor = (token) => requestMessage(appointment, hospital, linkFor(token));
  const reachable = !isLocalOnly(linkFor(''));

  const create = () => attempt(async () => {
    setCopied(false);
    setOpened(false);
    setRequest(await api.requestLocation(id));
  });

  // Once only: every new link stops the one before it, which may have been sent already.
  const prepared = useRef(false);
  const prepare = isNew && reachable && Boolean(phone) && !invite && !request;
  useEffect(() => {
    if (!prepare || prepared.current) return;
    prepared.current = true;
    create();
  });

  // The tab must open during the click itself, or the browser blocks it as a pop-up.
  function sendOnWhatsApp() {
    const tab = window.open('', '_blank');
    attempt(async () => {
      try {
        const created = await api.requestLocation(id);
        setCopied(false);
        setOpened(Boolean(tab));
        setRequest(created);
        if (!tab) throw new Error('Your browser blocked the new tab. Press Send on WhatsApp below.');
        tab.opener = null;
        tab.location.replace(whatsAppLink(created.phone, messageFor(created.token)));
      } catch (error) {
        tab?.close();
        throw error;
      }
    });
  }

  const copy = () => attempt(async () => {
    await navigator.clipboard.writeText(messageFor(request.token));
    setCopied(true);
  });

  const sharing = tracking.state !== 'not_sharing';
  return (
    <section className="request" aria-label="Location request">
      {editing || !phone ? (
        <form className="request-phone" onSubmit={savePhone}>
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
          <button type="button" className="link" onClick={() => { setDraft(phone); setEditing(true); }}>
            Change
          </button>
        </p>
      )}
      {problem && <p className="note error" role="alert">{problem}</p>}
      {phone && !editing && !sharing && (
        <>
          {invite && (
            <p className={invite.declined ? 'note warn' : 'note'} role="status">
              {invite.declined ? 'The patient chose not to share their location.'
                : `Link created ${formatAgo(invite.created_at, now)}. The patient has not allowed it yet.`}
            </p>
          )}
          {!reachable && (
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
                {request ? (
                  <a className="button" href={linkFor(request.token)} target="_blank" rel="noreferrer">
                    Try it on this computer
                  </a>
                ) : (
                  <button type="button" className="button" disabled={busy} onClick={create}>
                    Create a test link
                  </button>
                )}
              </div>
            </>
          )}
          {reachable && !request && (
            <div className="actions">
              <button type="button" className="button whatsapp" disabled={busy} onClick={sendOnWhatsApp}>
                Send on WhatsApp
              </button>
              <button type="button" className="button" disabled={busy} onClick={create}>Other ways</button>
            </div>
          )}
          {reachable && request && (
            <>
              <p className="fine">
                {opened ? 'Press send in WhatsApp.' : 'The link is ready to send.'}{' '}
                Tracking starts when the patient presses Allow.
              </p>
              <p className="request-link">{linkFor(request.token)}</p>
              <div className="actions">
                <a className="button whatsapp" href={whatsAppLink(request.phone, messageFor(request.token))}
                  target="_blank" rel="noreferrer" onClick={() => setOpened(true)}>
                  {opened ? 'Open WhatsApp' : 'Send on WhatsApp'}
                </a>
                <a className="button" href={smsLink(request.phone, messageFor(request.token))}>Send by SMS</a>
                <button type="button" className="button" onClick={copy}>
                  {copied ? 'Copied' : 'Copy message'}
                </button>
              </div>
            </>
          )}
        </>
      )}
      {sharing && tracking.started_at && (
        <p className="fine">The patient allowed tracking at {formatTime(tracking.started_at)}.</p>
      )}
    </section>
  );
}
