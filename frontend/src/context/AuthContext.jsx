import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authApi } from '../api/authApi';
import { TOKEN_KEY } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [health, setHealth] = useState(null);

  const fetchHealth = useCallback(async () => {
    try {
      const data = await authApi.health();
      setHealth(data);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      await fetchHealth();
      const token = localStorage.getItem(TOKEN_KEY);
      if (token) {
        try {
          const me = await authApi.me();
          if (active) setUser(me);
        } catch {
          localStorage.removeItem(TOKEN_KEY);
        }
      }
      if (active) setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [fetchHealth]);

  const saveSession = useCallback((authResponse) => {
    localStorage.setItem(TOKEN_KEY, authResponse.access_token);
    setUser(authResponse.user);
    return authResponse.user;
  }, []);

  const login = useCallback(async (payload) => saveSession(await authApi.login(payload)), [saveSession]);
  const register = useCallback(async (payload) => saveSession(await authApi.register(payload)), [saveSession]);
  const startDemo = useCallback(async () => saveSession(await authApi.demo()), [saveSession]);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, health, login, register, startDemo, logout, fetchHealth }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
