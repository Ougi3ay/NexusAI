import { useState, type FormEvent } from "react";
import nexusLogo from "@/assets/nexus-logo.svg";
import { Button, Field, Input, PasswordInput } from "@/components/ui";
import type { LoginPayload, RegisterPayload } from "../api/types";

type AuthMode = "login" | "register";

interface AuthFormProps {
  error: string | null;
  submitting: boolean;
  onLogin: (payload: LoginPayload) => Promise<void>;
  onRegister: (payload: RegisterPayload) => Promise<void>;
}

export function AuthForm({ error, submitting, onLogin, onRegister }: AuthFormProps) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const isRegister = mode === "register";
  const displayError = localError ?? error;

  const switchMode = (nextMode: AuthMode) => {
    setMode(nextMode);
    setLocalError(null);
    setConfirmPassword("");
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setLocalError(null);

    const trimmedEmail = email.trim();
    if (isRegister && password !== confirmPassword) {
      setLocalError("Passwords do not match.");
      return;
    }

    try {
      if (isRegister) {
        await onRegister({ email: trimmedEmail, password });
      } else {
        await onLogin({ email: trimmedEmail, password });
      }
    } catch {
      // Server error state is managed by useAuthSession
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="flex w-full max-w-sm flex-col gap-5 rounded-2xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="space-y-1.5">
        <div className="flex items-center gap-2.5 lg:hidden">
          <img
            src={nexusLogo}
            alt="Nexus AI"
            className="h-8 w-8 rounded-lg"
          />
          <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Nexus AI
          </span>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
          {isRegister ? "Create an account" : "Welcome back"}
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          {isRegister
            ? "Set up your workspace credentials to get started."
            : "Sign in to access your agents, RAG documents, and chats."}
        </p>
      </div>

      <div
        role="tablist"
        aria-label="Authentication mode"
        className="grid grid-cols-2 rounded-xl bg-slate-100 p-1 text-xs font-medium dark:bg-slate-800/80"
      >
        <button
          type="button"
          role="tab"
          aria-selected={!isRegister}
          onClick={() => switchMode("login")}
          className={`rounded-lg py-2 transition-all ${
            !isRegister
              ? "bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-slate-100"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
          }`}
        >
          Sign In
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={isRegister}
          onClick={() => switchMode("register")}
          className={`rounded-lg py-2 transition-all ${
            isRegister
              ? "bg-white text-slate-900 shadow-xs dark:bg-slate-950 dark:text-slate-100"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
          }`}
        >
          Register
        </button>
      </div>

      {displayError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-200"
        >
          {displayError}
        </div>
      )}

      <div className="space-y-4">
        <Field htmlFor="auth-email" label="Email address">
          <Input
            id="auth-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="dev@nexus.ai"
            autoComplete="email"
            required
          />
        </Field>

        <Field
          htmlFor="auth-password"
          label="Password"
          hint={isRegister ? "Min 8 characters" : undefined}
        >
          <PasswordInput
            id="auth-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={isRegister ? "Create a password" : "Enter your password"}
            minLength={isRegister ? 8 : 1}
            autoComplete={isRegister ? "new-password" : "current-password"}
            required
            className="font-sans pr-14"
          />
        </Field>

        {isRegister && (
          <Field htmlFor="auth-confirm-password" label="Confirm password">
            <PasswordInput
              id="auth-confirm-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your password"
              minLength={8}
              autoComplete="new-password"
              required
              className="font-sans pr-14"
            />
          </Field>
        )}
      </div>

      <Button type="submit" variant="primary" loading={submitting} className="w-full">
        {submitting
          ? isRegister
            ? "Creating account..."
            : "Signing in..."
          : isRegister
            ? "Create Account"
            : "Sign In"}
      </Button>
    </form>
  );
}