import React, { useEffect, useState } from "react";
import { ArrowLeft, Eye, EyeOff, KeyRound, Lock, Mail, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

type AuthMode = "login" | "register" | "forgot";
type ForgotStep = "request" | "verify" | "reset";

const GMAIL_REGEX = /^[a-zA-Z0-9._%+-]+@(gmail\.com|googlemail\.com)$/i;

export const LoginPage: React.FC = () => {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [department, setDepartment] = useState("Operations");
  const [showPassword, setShowPassword] = useState(false);

  // Forgot Password via Gmail OTP state
  const [forgotStep, setForgotStep] = useState<ForgotStep>("request");
  const [forgotGmail, setForgotGmail] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [otpNotice, setOtpNotice] = useState<string | null>(null);
  const [devOtpPreview, setDevOtpPreview] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);

  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const t = window.setTimeout(() => setResendCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [resendCooldown]);

  const switchMode = (next: AuthMode) => {
    setMode(next);
    setError(null);
    setSuccessMsg(null);
    if (next === "forgot") {
      setForgotStep("request");
      setForgotGmail(GMAIL_REGEX.test(email.trim()) ? email.trim() : "");
      setOtpCode("");
      setNewPassword("");
      setConfirmPassword("");
      setOtpNotice(null);
      setDevOtpPreview(null);
    }
  };

  const handleLoginOrRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), fullName, password, department);
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestOtp = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    const cleaned = forgotGmail.trim().toLowerCase();
    if (!GMAIL_REGEX.test(cleaned)) {
      setError("Please enter a valid Gmail ID (ending with @gmail.com).");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.requestPasswordResetOtp(cleaned);
      setForgotGmail(cleaned);
      setForgotStep("verify");
      setOtpNotice(res.message);
      setDevOtpPreview(res.dev_otp || null);
      setResendCooldown(30);
    } catch (err: any) {
      setError(err.message || "Unable to send OTP.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const cleanedOtp = otpCode.trim();
    if (!/^\d{6}$/.test(cleanedOtp)) {
      setError("Please enter the 6-digit numeric OTP sent to your Gmail ID.");
      return;
    }
    setSubmitting(true);
    try {
      await api.verifyPasswordResetOtp(forgotGmail, cleanedOtp);
      setForgotStep("reset");
      setSuccessMsg("OTP verified. Enter a new password below.");
    } catch (err: any) {
      setError(err.message || "Invalid or expired OTP.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (newPassword.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.resetPasswordWithOtp(forgotGmail, otpCode.trim(), newPassword);
      setMode("login");
      setEmail(forgotGmail);
      setPassword("");
      setSuccessMsg(res.message);
    } catch (err: any) {
      setError(err.message || "Password reset failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-[#0F1E36] px-4 py-10">
      <div className="mx-auto grid w-full max-w-4xl overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl lg:grid-cols-5">
        <div className="flex flex-col justify-between bg-[#13294B] p-8 text-white lg:col-span-2">
          <div>
            <div className="inline-flex items-center gap-2 rounded border border-white/20 bg-white/10 px-2.5 py-1 text-xs font-medium text-blue-100">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Private Audio Intelligence
            </div>
            <h1 className="mt-5 text-2xl font-bold tracking-tight">VOICEBRIDGE</h1>
            <p className="mt-1 text-sm text-blue-200">From Conversations to Clarity</p>
            <p className="mt-5 text-xs leading-relaxed text-slate-300">
              Transform lengthy audio recordings into timestamped, verifiable transcripts, objective statement comparisons, and structured PDF reports — without asking how you use your recordings.
            </p>
          </div>

          <div className="mt-8 border-t border-white/15 pt-4 text-[11px] leading-relaxed text-slate-300">
            <p className="font-semibold text-white">Governance Commitments</p>
            <ul className="mt-1.5 space-y-1">
              <li>• Source claims separated from AI drafts</li>
              <li>• No speaker identity guessing or deception scoring</li>
              <li>• Mandatory human-review status tracking</li>
            </ul>
          </div>
        </div>

        <div className="p-8 lg:col-span-3">
          <div className="flex items-center justify-between border-b border-slate-200 pb-4">
            <h2 className="text-lg font-semibold text-[#0F1E36]">
              {mode === "login"
                ? "Sign In to Workspace"
                : mode === "register"
                ? "Create Analyst Account"
                : "Reset Password via Gmail OTP"}
            </h2>
            {mode !== "forgot" ? (
              <button
                type="button"
                onClick={() => switchMode(mode === "login" ? "register" : "login")}
                className="text-xs font-medium text-[#1D4ED8] hover:underline"
              >
                {mode === "login" ? "Create account" : "Back to sign in"}
              </button>
            ) : (
              <button
                type="button"
                onClick={() => switchMode("login")}
                className="inline-flex items-center gap-1 text-xs font-medium text-[#1D4ED8] hover:underline"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Back to sign in
              </button>
            )}
          </div>

          {successMsg && (
            <p
              role="status"
              className="mt-4 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800"
            >
              {successMsg}
            </p>
          )}

          {mode !== "forgot" ? (
            <form onSubmit={handleLoginOrRegister} className="mt-5 space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label htmlFor="full-name" className="block text-xs font-medium text-slate-700">
                      Full Name
                    </label>
                    <input
                      id="full-name"
                      name="full_name"
                      type="text"
                      required
                      autoComplete="name"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="e.g., Jordan Ellis"
                      className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="department" className="block text-xs font-medium text-slate-700">
                      Department / Unit
                    </label>
                    <input
                      id="department"
                      name="department"
                      type="text"
                      value={department}
                      onChange={(e) => setDepartment(e.target.value)}
                      className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </>
              )}

              <div>
                <label htmlFor="login-email" className="block text-xs font-medium text-slate-700">
                  {mode === "register" ? "Gmail ID (or Institutional Email)" : "Email / Gmail ID"}
                </label>
                {mode === "register" && (
                  <p id="reg-email-hint" className="mt-0.5 text-[11px] text-slate-500">
                    Use a @gmail.com address to enable self-service OTP password recovery.
                  </p>
                )}
                <input
                  id="login-email"
                  name="email"
                  type="email"
                  required
                  autoComplete="username"
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  aria-describedby={mode === "register" ? "reg-email-hint" : undefined}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@gmail.com"
                  className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label htmlFor="login-password" className="block text-xs font-medium text-slate-700">
                    Password
                  </label>
                  {mode === "login" && (
                    <button
                      type="button"
                      onClick={() => switchMode("forgot")}
                      className="text-xs font-medium text-[#1D4ED8] hover:underline"
                    >
                      Forgot password?
                    </button>
                  )}
                </div>
                <div className="relative mt-1">
                  <input
                    id="login-password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={mode === "register" ? 8 : 4}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === "register" ? "Minimum 8 characters" : "Enter your password"}
                    className="w-full rounded border border-slate-300 py-2 pr-10 pl-3 text-sm"
                  />
                  <button
                    type="button"
                    aria-pressed={showPassword}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute top-1.5 right-2 rounded p-1 text-slate-500 hover:bg-slate-100"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>

              {error && (
                <p role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded bg-[#0F1E36] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#172e52] disabled:opacity-60"
              >
                <Lock className="h-4 w-4" aria-hidden="true" />
                {submitting
                  ? "Authenticating..."
                  : mode === "login"
                  ? "Sign In"
                  : "Create Account"}
              </button>
            </form>
          ) : (
            <div className="mt-5 space-y-4">
              {forgotStep === "request" && (
                <form onSubmit={handleRequestOtp} className="space-y-4">
                  <p className="text-xs leading-relaxed text-slate-600">
                    Enter your registered <strong>Gmail ID</strong> (`@gmail.com`) to receive a 6-digit one-time verification code (OTP).
                  </p>
                  <div>
                    <label htmlFor="forgot-gmail" className="block text-xs font-medium text-slate-700">
                      Registered Gmail ID
                    </label>
                    <input
                      id="forgot-gmail"
                      name="gmail"
                      type="email"
                      required
                      autoComplete="email"
                      autoCorrect="off"
                      autoCapitalize="none"
                      spellCheck={false}
                      value={forgotGmail}
                      onChange={(e) => setForgotGmail(e.target.value)}
                      placeholder="yourname@gmail.com"
                      className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>

                  {error && (
                    <p role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
                      {error}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={submitting}
                    className="flex w-full items-center justify-center gap-2 rounded bg-[#0F1E36] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#172e52] disabled:opacity-60"
                  >
                    <Mail className="h-4 w-4" aria-hidden="true" />
                    {submitting ? "Sending OTP..." : "Send 6-Digit OTP to Gmail"}
                  </button>
                </form>
              )}

              {forgotStep === "verify" && (
                <form onSubmit={handleVerifyOtp} className="space-y-4">
                  {otpNotice && (
                    <div className="rounded border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-950">
                      <p>{otpNotice}</p>
                      {devOtpPreview && (
                        <p className="mt-1.5 font-mono text-sm font-bold text-[#0F1E36]">
                          Development OTP Preview: {devOtpPreview}
                        </p>
                      )}
                    </div>
                  )}

                  <div>
                    <label htmlFor="otp-input" className="block text-xs font-medium text-slate-700">
                      6-Digit OTP sent to {forgotGmail}
                    </label>
                    <input
                      id="otp-input"
                      name="otp"
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      required
                      maxLength={6}
                      pattern="\d{6}"
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      placeholder="Enter 6-digit OTP"
                      className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-center font-mono text-base tracking-[0.35em]"
                    />
                  </div>

                  {error && (
                    <p role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
                      {error}
                    </p>
                  )}

                  <div className="flex flex-col gap-2 sm:flex-row">
                    <button
                      type="submit"
                      disabled={submitting}
                      className="flex flex-1 items-center justify-center gap-2 rounded bg-[#0F1E36] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#172e52] disabled:opacity-60"
                    >
                      <KeyRound className="h-4 w-4" aria-hidden="true" />
                      {submitting ? "Verifying..." : "Verify OTP"}
                    </button>
                    <button
                      type="button"
                      disabled={submitting || resendCooldown > 0}
                      onClick={() => handleRequestOtp()}
                      className="rounded border border-slate-300 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      {resendCooldown > 0 ? `Resend in ${resendCooldown}s` : "Resend OTP"}
                    </button>
                  </div>
                </form>
              )}

              {forgotStep === "reset" && (
                <form onSubmit={handleResetPassword} className="space-y-4">
                  <div>
                    <label htmlFor="new-password" className="block text-xs font-medium text-slate-700">
                      New Password
                    </label>
                    <div className="relative mt-1">
                      <input
                        id="new-password"
                        name="new_password"
                        type={showNewPassword ? "text" : "password"}
                        required
                        minLength={8}
                        autoComplete="new-password"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        placeholder="Minimum 8 characters"
                        className="w-full rounded border border-slate-300 py-2 pr-10 pl-3 text-sm"
                      />
                      <button
                        type="button"
                        aria-pressed={showNewPassword}
                        aria-label={showNewPassword ? "Hide new password" : "Show new password"}
                        onClick={() => setShowNewPassword((v) => !v)}
                        className="absolute top-1.5 right-2 rounded p-1 text-slate-500 hover:bg-slate-100"
                      >
                        {showNewPassword ? (
                          <EyeOff className="h-4 w-4" aria-hidden="true" />
                        ) : (
                          <Eye className="h-4 w-4" aria-hidden="true" />
                        )}
                      </button>
                    </div>
                  </div>

                  <div>
                    <label htmlFor="confirm-password" className="block text-xs font-medium text-slate-700">
                      Confirm New Password
                    </label>
                    <input
                      id="confirm-password"
                      name="confirm_password"
                      type={showNewPassword ? "text" : "password"}
                      required
                      minLength={8}
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter new password"
                      className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>

                  {error && (
                    <p role="alert" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
                      {error}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={submitting}
                    className="flex w-full items-center justify-center gap-2 rounded bg-[#0F1E36] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#172e52] disabled:opacity-60"
                  >
                    <Lock className="h-4 w-4" aria-hidden="true" />
                    {submitting ? "Updating Password..." : "Update Password"}
                  </button>
                </form>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
