import { useAuth } from '../auth/AuthContext.jsx';

export default function TopBar({ title, children }) {
  const { user, logout } = useAuth();
  return (
    <header className="topbar">
      <h1>{title}</h1>
      <div className="topbar-meta">
        {children}
        <span className="topbar-user">{user?.name}</span>
        <button type="button" className="button quiet" onClick={logout}>Sign out</button>
      </div>
    </header>
  );
}
