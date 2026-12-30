import { useEffect, useState } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { api } from '../api/client.js';
import signInMap from '../assets/signin-map.webp';
import { homeFor, useAuth } from '../auth/AuthContext.jsx';

export default function LoginPage() {
  const { user, login } = useAuth();
  const from = useLocation().state?.from;
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    api.config(controller.signal).then((c) => setDemo(c.demo_mode), () => {});
    return () => controller.abort();
  }, []);

  if (user) return <Navigate to={homeFor(user)} replace />;

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(username, password);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <div className="login-map" style={{ backgroundImage: `url(${signInMap})` }}>
        <small>© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors</small>
      </div>
      <form onSubmit={submit}>
        <h1>Patient arrivals</h1>
        <p>
          {from === '/doctor' || from === '/staff' ? 'Sign in to see who is on the way.'
            : from === '/patient' ? 'Sign in to see your appointment and share your journey.'
              : 'Sign in as a patient, a doctor or hospital staff.'}
        </p>
        <label>
          Username
          <input value={username} onChange={(e) => setUsername(e.target.value)}
            autoComplete="username" autoCapitalize="none" required autoFocus />
        </label>
        <label>
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password" required />
        </label>
        {error && <p className="note error" role="alert">{error}</p>}
        <button className="button primary" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        {demo && (
          <p className="login-hint">
            Demo accounts: <code>dr.mehra</code> (doctor), <code>reception</code> (staff),{' '}
            <code>vikram</code> or <code>rohan</code>{' '}
            (patients). The password is <code>DEMO_PASSWORD</code> in <code>backend/.env</code>.
            All people are fictional.
          </p>
        )}
      </form>
    </main>
  );
}
