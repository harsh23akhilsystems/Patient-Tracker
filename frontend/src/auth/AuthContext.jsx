import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, sessionStore, setUnauthorizedHandler } from '../api/client.js';

const AuthContext = createContext(null);

export const homeFor = (user) => `/${user.role}`;

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => sessionStore.load()?.user ?? null);

  const logout = useCallback(() => {
    sessionStore.clear();
    setUser(null);
  }, []);

  const login = useCallback(async (username, password) => {
    const { access_token: token, user: signedIn } = await api.login(username, password);
    sessionStore.save({ token, user: signedIn });
    setUser(signedIn);
    return signedIn;
  }, []);

  useEffect(() => setUnauthorizedHandler(logout), [logout]);

  const value = useMemo(() => ({ user, login, logout }), [user, login, logout]);
  return <AuthContext value={value}>{children}</AuthContext>;
}

export const useAuth = () => useContext(AuthContext);
