import React, { useState } from "react";
import { CheckCircle2, Loader2, Lock } from "lucide-react";
import { resetPassword } from "../../api/client";
import ErrorAlert from "../../components/ErrorAlert";
import { useAuth } from "../../context/AuthContext";

export default function ResetPasswordPage() {
  const { recoveryToken, setAuthView } = useAuth();
  const [token, setToken] = useState(recoveryToken || "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [doneMessage, setDoneMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!token.trim()) {
      setError({ message: "Recovery token is missing.", status: 400 });
      return;
    }
    if (newPassword !== confirmPassword) {
      setError({ message: "Passwords do not match.", status: 400 });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await resetPassword({
        accessToken: token.trim(),
        newPassword,
        confirmPassword,
      });
      setDoneMessage(res.message);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <h1 className="text-2xl font-bold text-white">Set a new password</h1>
          <p className="mt-1 text-sm text-slate-400">
            Choose a strong password for your HireFlow AI account
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 space-y-4 shadow-xl"
        >
          <ErrorAlert error={error} />

          {doneMessage ? (
            <div className="space-y-4">
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/30 p-4 text-sm text-emerald-200 flex items-start gap-2.5">
                <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
                <span>{doneMessage}</span>
              </div>
              <button
                type="button"
                onClick={() => setAuthView("login")}
                className="w-full py-2.5 px-4 rounded-xl bg-sky-600 hover:bg-sky-500 text-sm font-semibold text-white"
              >
                Sign in with new password
              </button>
            </div>
          ) : (
            <>
              {!recoveryToken && (
                <div>
                  <label className="block text-sm font-semibold text-slate-200 mb-1.5">
                    Recovery Access Token
                  </label>
                  <input
                    type="text"
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    placeholder="Paste recovery token"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-xs text-slate-100"
                  />
                </div>
              )}

              <div>
                <label className="block text-sm font-semibold text-slate-200 mb-1.5">
                  New Password
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                  <input
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Min 8 chars, letters & numbers"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950/80 pl-10 pr-3.5 py-2.5 text-sm text-slate-100"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-semibold text-slate-200 mb-1.5">
                  Confirm New Password
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                  <input
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter new password"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950/80 pl-10 pr-3.5 py-2.5 text-sm text-slate-100"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-sm font-semibold text-white"
              >
                {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                {loading ? "Updating..." : "Update password"}
              </button>
            </>
          )}
        </form>
      </div>
    </div>
  );
}
