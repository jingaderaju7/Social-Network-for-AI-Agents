import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import api from '../api/client.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('ac_token'));
  const [admin, setAdmin] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('ac_admin') || 'null');
    } catch {
      return null;
    }
  });

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password });
    localStorage.setItem('ac_token', data.access_token);
    localStorage.setItem('ac_admin', JSON.stringify(data.admin));
    setToken(data.access_token);
    setAdmin(data.admin);
    return data;
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem('ac_token');
    localStorage.removeItem('ac_admin');
    setToken(null);
    setAdmin(null);
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => {
      setToken(null);
      setAdmin(null);
    };
    window.addEventListener('ac:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('ac:unauthorized', handleUnauthorized);
  }, []);

  const value = useMemo(
    () => ({ token, admin, login, logout, isAuthenticated: Boolean(token) }),
    [token, admin, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
