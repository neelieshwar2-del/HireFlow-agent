import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";

const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY || "AIzaSyAk-Pc2aZOblddxhhWJJ9nJ60TSWmPUWEc",
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || "hireflow-ai-2778f.firebaseapp.com",
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID || "hireflow-ai-2778f",
  storageBucket:
    import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || "hireflow-ai-2778f.firebasestorage.app",
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || "801229543444",
  appId:
    import.meta.env.VITE_FIREBASE_APP_ID || "1:801229543444:web:8cb66589d92023e8186f01",
  measurementId: import.meta.env.VITE_FIREBASE_MEASUREMENT_ID || "G-77KN3SB6JB",
};

export const firebaseApp = initializeApp(firebaseConfig);
export const auth = getAuth(firebaseApp);
export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account" });
