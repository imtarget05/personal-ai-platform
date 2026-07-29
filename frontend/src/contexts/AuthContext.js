import React, { createContext, useContext, useState, useEffect } from 'react';

const STORAGE_KEY = 'pap_auth';
const USERS_KEY = 'pap_users';

const AuthContext = createContext(null);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}

function getUsers() {
  try {
    const raw = localStorage.getItem(USERS_KEY);
    return raw ? JSON.parse(raw) : { admin: 'admin123' };
  } catch {
    return { admin: 'admin123' };
  }
}

function saveUsers(users) {
  localStorage.setItem(USERS_KEY, JSON.stringify(users));
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    if (user) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  }, [user]);

  const login = (username, password) => {
    const users = getUsers();
    const stored = users[username];
    if (!stored || stored !== password) {
      throw new Error('Invalid username or password');
    }
    setUser({ username, loginAt: new Date().toISOString() });
  };

  const register = (username, password) => {
    if (!username || !password || password.length < 4) {
      throw new Error('Username required and password must be at least 4 characters');
    }
    const users = getUsers();
    if (users[username]) {
      throw new Error('Username already exists');
    }
    users[username] = password;
    saveUsers(users);
    setUser({ username, loginAt: new Date().toISOString() });
  };

  const logout = () => setUser(null);

  return (
    <AuthContext.Provider value={{ user, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
