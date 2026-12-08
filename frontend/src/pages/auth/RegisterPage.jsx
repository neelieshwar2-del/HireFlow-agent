import React, { useState } from "react";
import { CheckCircle2, Eye, EyeOff, Loader2, Lock, Mail, User } from "lucide-react";
import ErrorAlert from "../../components/ErrorAlert";
import GoogleSignInButton from "../../components/GoogleSignInButton";
import { useAuth } from "../../context/AuthContext";

export default function RegisterPage() {
  const { register, signInWithGoogle, oauthError, setOauthError, setAuthView } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [error, setError] = useState(null);
  const [verificationSent, setVerificationSent] = useState(false);

  const handleGoogleSignIn = async () => {
    setError(null);
    setOauthError(null);
    setGoogleLoading(true);
    try {
      await signInWithGoogle();
    } catch (err) {
      setError({ message: err.message || "Google sign-up failed.", status: 400 });
      setGoogleLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!fullName.trim()) {
      setError({ message: "Full name is required.", status: 400 });
      return;
    }
    if (!email.trim() || !email.includes("@")) {
      setError({ message: "Please enter a valid work email address.", status: 400 });
      return;
    }
    if (password.length < 8 || !/[a-zA-Z]/.test(password) || !/\d/.test(password)) {
      setError({
        message: "Password must be at least 8 characters and include a letter and a number.",
        status: 400,
      });
      return;
    }
    if (password !== confirmPassword) {
      setError({ message: "Passwords do not match.", status: 400 });
      return;
    }
    if (!termsAccepted) {
      setError({ message: "You must accept the terms and conditions.", status: 400 });
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await register({
        fullName: fullName.trim(),
        email: email.trim(),
        password,
        confirmPassword,
        termsAccepted,
      });
      if (data.requires_email_verification) {
        setVerificationSent(true);
      }
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  if (verificationSent) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
        <div className="w-full max-w-md rounded-2xl border border-emerald-500/30 bg-slate-900/80 p-6 text-center space-y-4">
          <CheckCircle2 className="h-10 w-10 text-emerald-400 mx-auto" />
          <h2 className="text-xl font-bold text-white">Verify your email</h2>
          <p className="text-sm text-slate-300">
            We sent a verification link to <strong>{email}</strong>. Please confirm your email
            before signing in.
          </p>
          <button
            type="button"
            onClick={() => setAuthView("login")}
            className="w-full py-2.5 px-4 rounded-xl bg-sky-600 hover:bg-sky-500 text-sm font-semibold text-white transition"
          >
            Back to Sign in
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <div className="h-12 w-12 rounded-2xl bg-gradient-to-br from-sky-500 to-violet-600 flex items-center justify-center font-bold text-lg text-white shadow-lg shadow-sky-500/25">
            HF
          </div>
          <h1 className="mt-4 text-2xl font-bold text-white tracking-tight">Create your account</h1>
          <p className="mt-1 text-sm text-slate-400">
            Start automating recruitment securely with HireFlow AI
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 space-y-4 shadow-xl"
        >
          <ErrorAlert error={error || oauthError} />

          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">Full Name</label>
            <div className="relative">
              <User className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Jane Doe"
                className="w-full rounded-xl border border-slate-700 bg-slate-950/80 pl-10 pr-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">Work Email</label>
            <div className="relative">
              <Mail className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="jane@company.com"
                className="w-full rounded-xl border border-slate-700 bg-slate-950/80 pl-10 pr-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Min 8 chars, letters & numbers"
                className="w-full rounded-xl border border-slate-700 bg-slate-950/80 pl-10 pr-10 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-200"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-sm font-semibold text-slate-200 mb-1.5">
              Confirm Password
            </label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                className="w-full rounded-xl border border-slate-700 bg-slate-950/80 pl-10 pr-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <label className="flex items-start gap-2.5 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={termsAccepted}
              onChange={(e) => setTermsAccepted(e.target.checked)}
              className="mt-0.5 rounded border-slate-600 bg-slate-950 text-sky-500 focus:ring-sky-500"
            />
            <span>
              I accept the HireFlow AI Terms of Service and Privacy Policy for recruitment data
              processing.
            </span>
          </label>

          <button
            type="submit"
            disabled={loading || googleLoading}
            className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white transition"
          >
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {loading ? "Creating account..." : "Create account"}
          </button>

          <GoogleSignInButton
            onClick={handleGoogleSignIn}
            loading={googleLoading}
            disabled={loading}
          />

          <p className="text-center text-xs text-slate-400 pt-2 border-t border-slate-800">
            Already have an account?{" "}
            <button
              type="button"
              onClick={() => setAuthView("login")}
              className="text-sky-400 hover:text-sky-300 font-semibold"
            >
              Sign in
            </button>
          </p>
        </form>
      </div>
    </div>
  );
}
