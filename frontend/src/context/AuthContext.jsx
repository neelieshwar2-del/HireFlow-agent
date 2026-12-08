import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  configureApiAuth,
  getProfile,
  loginUser,
  logoutUser,
  refreshAuthSession,
  registerUser,
} from "../api/client";

const AUTH_STORAGE_KEY = "hireflow_auth_session_v1";

const AuthContext = createContext(null);

function readStoredAuth() {
  for (const storage of [localStorage, sessionStorage]) {
    try {
      const raw = storage.getItem(AUTH_STORAGE_KEY);
      if (raw) {
        return { ...JSON.parse(raw), rememberMe: storage === localStorage };
      }
    } catch {
      // Ignore storage errors
    }
  }
  return null;
}

function writeStoredAuth(data, rememberMe) {
  try {
    localStorage.removeItem(AUTH_STORAGE_KEY);
    sessionStorage.removeItem(AUTH_STORAGE_KEY);
    if (data) {
      const target = rememberMe ? localStorage : sessionStorage;
      target.setItem(AUTH_STORAGE_KEY, JSON.stringify(data));
    }
  } catch {
    // Ignore storage errors
  }
}

export function AuthProvider({ children }) {
  const [authState, setAuthState] = useState(() => readStoredAuth());
  const [initializing, setInitializing] = useState(true);
  const [authView, setAuthView] = useState(() => {
    const hash = window.location.hash || "";
    const params = new URLSearchParams(window.location.search);
    if (hash.includes("type=recovery") || params.get("mode") === "reset-password") {
      return "reset";
    }
    return "login";
  });
  const [recoveryToken, setRecoveryToken] = useState(() => {
    const hash = window.location.hash.replace(/^#/, "");
    const hashParams = new URLSearchParams(hash);
    return hashParams.get("access_token") || "";
  });

  const tokenRef = useRef(authState?.access_token || null);
  tokenRef.current = authState?.access_token || null;

  const clearAuth = useCallback(() => {
    tokenRef.current = null;
    setAuthState(null);
    writeStoredAuth(null, false);
    setAuthView("login");
    window.history.replaceState(null, "", "/");
  }, []);

  useEffect(() => {
    configureApiAuth(
      () => tokenRef.current,
      () => clearAuth()
    );
  }, [clearAuth]);

  useEffect(() => {
    let active = true;
    const verify = async () => {
      const stored = readStoredAuth();
      if (!stored?.access_token) {
        if (active) setInitializing(false);
        return;
      }
      tokenRef.current = stored.access_token;
      try {
        const profile = await getProfile();
        if (active) {
          const next = { ...stored, user: profile };
          setAuthState(next);
          writeStoredAuth(next, Boolean(stored.rememberMe));
        }
      } catch {
        if (stored.refresh_token) {
          try {
            const refreshed = await refreshAuthSession(stored.refresh_token);
            if (active) {
              const next = { ...refreshed, rememberMe: Boolean(stored.rememberMe) };
              tokenRef.current = refreshed.access_token;
              setAuthState(next);
              writeStoredAuth(next, Boolean(stored.rememberMe));
            }
          } catch {
            if (active) clearAuth();
          }
        } else if (active) {
          clearAuth();
        }
      } finally {
        if (active) setInitializing(false);
      }
    };
    verify();
    return () => {
      active = false;
    };
  }, [clearAuth]);

  const login = async ({ email, password, rememberMe }) => {
    const data = await loginUser({ email, password });
    const next = { ...data, rememberMe: Boolean(rememberMe) };
    tokenRef.current = data.access_token;
    setAuthState(next);
    writeStoredAuth(next, Boolean(rememberMe));
    window.history.replaceState(null, "", "/");
    return data;
  };

  const register = async (payload) => {
    const data = await registerUser(payload);
    if (data.access_token) {
      const next = { ...data, rememberMe: true };
      tokenRef.current = data.access_token;
      setAuthState(next);
      writeStoredAuth(next, true);
    }
    return data;
  };

  const logout = async () => {
    try {
      if (tokenRef.current) {
        await logoutUser();
      }
    } catch {
      // Ignore upstream sign-out errors during local logout
    } finally {
      clearAuth();
    }
  };

  const updateUserLocal = (updatedProfile) => {
    setAuthState((prev) => {
      if (!prev) return prev;
      const next = { ...prev, user: { ...prev.user, ...updatedProfile } };
      writeStoredAuth(next, Boolean(prev.rememberMe));
      return next;
    });
  };

  return (
    <AuthContext.Provider
      value={{
        user: authState?.user || null,
        isAuthenticated: Boolean(authState?.access_token && authState?.user),
        initializing,
        authView,
        setAuthView,
        recoveryToken,
        setRecoveryToken,
        login,
        register,
        logout,
        updateUserLocal,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
