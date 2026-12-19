import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { io } from 'socket.io-client';
import api from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('elcp_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem('elcp_token'));
  const [loading, setLoading] = useState(true);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('elcp_theme') === 'dark');
  const [unreadCount, setUnreadCount] = useState(0);
  const [liveEvent, setLiveEvent] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [socketConnected, setSocketConnected] = useState(false);
  const socketRef = useRef(null);

  const pushToast = useCallback((message, type = 'info') => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev.slice(-4), { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      localStorage.setItem('elcp_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('elcp_theme', 'light');
    }
  }, [darkMode]);

  const refreshProfile = useCallback(async () => {
    if (!localStorage.getItem('elcp_token')) {
      setLoading(false);
      return;
    }
    try {
      const res = await api.get('/auth/me');
      setUser(res.data.user);
      localStorage.setItem('elcp_user', JSON.stringify(res.data.user));
      const nres = await api.get('/notifications?per_page=1');
      setUnreadCount(nres.data.unread_count || 0);
    } catch {
      localStorage.removeItem('elcp_token');
      localStorage.removeItem('elcp_user');
      setUser(null);
      setToken(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  // Connect Flask-SocketIO when authenticated
  useEffect(() => {
    if (!token || !user) {
      if (socketRef.current) {
        socketRef.current.disconnect();
        socketRef.current = null;
      }
      setSocketConnected(false);
      return;
    }

    const socket = io('/', {
      auth: { token },
      transports: ['websocket', 'polling'],
      reconnectionAttempts: 5,
    });
    socketRef.current = socket;

    socket.on('connect', () => setSocketConnected(true));
    socket.on('disconnect', () => setSocketConnected(false));

    socket.on('notification_created', (notif) => {
      setUnreadCount((c) => c + 1);
      pushToast(notif.title || 'New notification', notif.priority === 'Critical' ? 'error' : 'info');
      setLiveEvent({ type: 'notification_created', payload: notif, ts: Date.now() });
    });

    socket.on('entity_updated', (evt) => {
      setLiveEvent({ type: 'entity_updated', payload: evt, ts: Date.now() });
    });

    socket.on('comment_added', (evt) => {
      setLiveEvent({ type: 'comment_added', payload: evt, ts: Date.now() });
    });

    socket.on('export_ready', (pkg) => {
      pushToast(`Export package ${pkg.job_code} is ready for download`, 'success');
      setLiveEvent({ type: 'export_ready', payload: pkg, ts: Date.now() });
    });

    return () => {
      socket.disconnect();
      socketRef.current = null;
    };
  }, [token, user?.id, pushToast]);

  const login = async (email, password) => {
    const res = await api.post('/auth/login', { email, password });
    const { access_token, user: u } = res.data;
    localStorage.setItem('elcp_token', access_token);
    localStorage.setItem('elcp_user', JSON.stringify(u));
    setToken(access_token);
    setUser(u);
    try {
      const nres = await api.get('/notifications?per_page=1');
      setUnreadCount(nres.data.unread_count || 0);
    } catch {}
    return u;
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {}
    localStorage.removeItem('elcp_token');
    localStorage.removeItem('elcp_user');
    setToken(null);
    setUser(null);
    setUnreadCount(0);
  };

  const hasPermission = useCallback(
    (module, action = 'view') => {
      if (!user) return false;
      if (user.portal_type === 'admin') return true;
      const perms = user.permissions || [];
      return perms.includes(`${module}.${action}`) || perms.includes(`${module}.manage`) || perms.includes('*');
    },
    [user]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        darkMode,
        setDarkMode,
        unreadCount,
        setUnreadCount,
        liveEvent,
        socketConnected,
        login,
        logout,
        refreshProfile,
        hasPermission,
        pushToast,
      }}
    >
      {children}
      {/* Toast Notifications */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`px-4 py-3 rounded-lg shadow-lg border text-sm font-medium flex items-center gap-2 transition-all ${
              t.type === 'error'
                ? 'bg-rose-600 text-white border-rose-700'
                : t.type === 'success'
                ? 'bg-emerald-600 text-white border-emerald-700'
                : 'bg-navy-900 text-white border-navy-700 dark:bg-sky-700 dark:border-sky-600'
            }`}
          >
            <span>{t.message}</span>
          </div>
        ))}
      </div>
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
