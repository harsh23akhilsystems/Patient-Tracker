import { useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { visitApi } from '../api/client.js';
import { usePolling } from '../hooks/usePolling.js';
import { Visit } from './PatientPage.jsx';

const POLL_MS = 10000;

/** Opened from a location request link: one visit, no sign-in, one tap to allow. */
export default function VisitPage() {
  const token = useLocation().hash.slice(1);
  return token ? <LinkedVisit key={token} token={token} /> : (
    <Frame>
      <p className="note error" role="alert">
        This link is incomplete. Open it again from your message.
      </p>
    </Frame>
  );
}

function LinkedVisit({ token }) {
  const client = useMemo(() => visitApi(token), [token]);
  const { data, error, replace } = usePolling(client.visit, POLL_MS);
  const [declined, setDeclined] = useState(false);
  const [problem, setProblem] = useState(null);

  async function decline() {
    setProblem(null);
    try {
      await client.decline();
      setDeclined(true);
    } catch (err) {
      setProblem(err.message);
    }
  }

  const failure = problem ?? error?.message;
  // Allowed in another tab, or the visit was closed: refusing is no longer the latest news.
  const refused = declined && data?.status === 'scheduled' && data.tracking.state === 'not_sharing';
  const expired = error?.code === 'link_expired';
  return (
    <Frame sharing={Boolean(data?.tracking.location) && !expired}>
      {failure && <p className="note error" role="alert">{failure}</p>}
      {!data && !error && <p className="empty">Loading your appointment…</p>}
      {data && !expired && (refused ? (
        <section className="sharing">
          <h2>Your location is not shared</h2>
          <p>The hospital has been told. Your appointment has not changed.</p>
          <div className="actions">
            <button type="button" className="button" onClick={() => setDeclined(false)}>
              I changed my mind
            </button>
          </div>
        </section>
      ) : (
        <Visit appointment={data} onUpdate={replace} client={client} onDecline={decline} />
      ))}
    </Frame>
  );
}

function Frame({ sharing, children }) {
  return (
    <>
      <header className="topbar"><h1>Your appointment</h1></header>
      <main className={sharing ? 'patient is-sharing' : 'patient'}>{children}</main>
    </>
  );
}
