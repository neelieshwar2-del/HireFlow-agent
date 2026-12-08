import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  browserLocalPersistence,
  browserSessionPersistence,
  createUserWithEmailAndPassword,
  EmailAuthProvider,
  onAuthStateChanged,
  reauthenticateWithCredential,
  sendEmailVerification,
  sendPasswordResetEmail,
  setPersistence,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updatePassword,
  updateProfile,
} from "firebase/auth";
import { configureApiAuth } from "../api/client";
import { auth, googleProvider } from "../lib/firebase";

const AuthContext = createContext(null);

function mapFirebaseError(err) {
  const code = err?.code || "";
  switch (code) {
    case "auth/invalid-credential":
    case "auth/wrong-password":
    case "auth/user-not-found":
      return "Invalid email or password.";
    case "auth/email-already-in-use":
      return "An account with this email already exists.";
    case "auth/weak-password":
      return "Password should be at least 6 characters.";
    case "auth/invalid-email":
      return "Please enter a valid email address.";
    case "auth/popup-closed-by-user":
    case "auth/cancelled-popup-request":
      return "Google sign-in was cancelled.";
    case "auth/popup-blocked":
      return "Pop-up was blocked by your browser. Please allow pop-ups and try again.";
    case "auth/too-many-requests":
      return "Too many attempts. Please wait a moment and try again.";
    case "auth/requires-recent-login":
      return "Please sign out and sign in again before changing your password.";
    default:
      return err?.message || "Authentication failed. Please try again.";
  }
}

function toUserProfile(fbUser, extras = {}) {
  return {
    id: fbUser.uid,
    email: fbUser.email || "",
    full_name: fbUser.displayName || extras.full_name || "",
    email_confirmed: Boolean(fbUser.emailVerified),
    company: extras.company || "",
    role_title: extras.role_title || "",
  };
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [initializing, setInitializing] = useState(true);
  const [authView, setAuthView] = useState("login");
  const [oauthError, setOauthError] = useState(null);
  const tokenRef = useRef(null);

  const clearAuth = useCallback(() => {
    tokenRef.current = null;
    setUser(null);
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
    const unsubscribe = onAuthStateChanged(auth, async (fbUser) => {
      if (fbUser) {
        try {
          const idToken = await fbUser.getIdToken();
          tokenRef.current = idToken;
          setUser((prev) =>
            toUserProfile(fbUser, {
              company: prev?.company || "",
              role_title: prev?.role_title || "",
            })
          );
        } catch {
          clearAuth();
        }
      } else {
        tokenRef.current = null;
        setUser(null);
      }
      setInitializing(false);
    });
    return () => unsubscribe();
  }, [clearAuth]);

  const login = async ({ email, password, rememberMe = true }) => {
    setOauthError(null);
    try {
      await setPersistence(
        auth,
        rememberMe ? browserLocalPersistence : browserSessionPersistence
      );
      const cred = await signInWithEmailAndPassword(auth, email, password);
      const idToken = await cred.user.getIdToken();
      tokenRef.current = idToken;
      const profile = toUserProfile(cred.user);
      setUser(profile);
      window.history.replaceState(null, "", "/");
      return { user: profile, access_token: idToken };
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const register = async ({ fullName, email, password }) => {
    setOauthError(null);
    try {
      const cred = await createUserWithEmailAndPassword(auth, email, password);
      if (fullName?.trim()) {
        await updateProfile(cred.user, { displayName: fullName.trim() });
      }
      sendEmailVerification(cred.user).catch(() => {});
      const idToken = await cred.user.getIdToken();
      tokenRef.current = idToken;
      const profile = toUserProfile(cred.user, { full_name: fullName?.trim() });
      setUser(profile);
      window.history.replaceState(null, "", "/");
      return { user: profile, access_token: idToken, requires_email_verification: false };
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const signInWithGoogle = async () => {
    setOauthError(null);
    try {
      await setPersistence(auth, browserLocalPersistence);
      const cred = await signInWithPopup(auth, googleProvider);
      const idToken = await cred.user.getIdToken();
      tokenRef.current = idToken;
      const profile = toUserProfile(cred.user);
      setUser(profile);
      window.history.replaceState(null, "", "/");
      return { user: profile, access_token: idToken };
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const sendPasswordReset = async (email) => {
    try {
      await sendPasswordResetEmail(auth, email);
      return {
        message: "If an account exists for that email, a password reset link has been sent.",
      };
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const updateProfileDetails = async ({ fullName, company, roleTitle }) => {
    const current = auth.currentUser;
    if (!current) throw new Error("Not authenticated.");
    if (fullName?.trim() && fullName.trim() !== current.displayName) {
      await updateProfile(current, { displayName: fullName.trim() });
    }
    const updated = toUserProfile(current, {
      full_name: fullName?.trim(),
      company: company || "",
      role_title: roleTitle || "",
    });
    setUser(updated);
    return updated;
  };

  const changeUserPassword = async ({ currentPassword, newPassword }) => {
    const current = auth.currentUser;
    if (!current || !current.email) throw new Error("Not authenticated.");
    try {
      const credential = EmailAuthProvider.credential(current.email, currentPassword);
      await reauthenticateWithCredential(current, credential);
      await updatePassword(current, newPassword);
      return { message: "Password updated successfully." };
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const logout = async () => {
    try {
      await signOut(auth);
    } finally {
      clearAuth();
    }
  };

  const updateUserLocal = (updatedProfile) => {
    setUser((prev) => (prev ? { ...prev, ...updatedProfile } : prev));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        initializing,
        authView,
        setAuthView,
        oauthError,
        setOauthError,
        login,
        register,
        signInWithGoogle,
        sendPasswordReset,
        updateProfileDetails,
        changeUserPassword,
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
