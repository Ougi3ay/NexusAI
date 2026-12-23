import { ToastProvider } from "@/components/ui";
import { AppShell } from "./AppShell";
import { AuthPage, useAuthSession } from "@/features/auth";

export function App() {
  const {
    user,
    authenticated,
    checkingSession,
    authError,
    loggingIn,
    registering,
    signIn,
    registerAccount,
    signOut,
  } = useAuthSession();

  return (
    <ToastProvider maxToasts={4}>
      {checkingSession ? (
        <div className="flex h-screen flex-col items-center justify-center gap-3 bg-white text-sm text-slate-500 dark:bg-slate-950 dark:text-slate-400">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-200 border-t-slate-900 dark:border-slate-800 dark:border-t-slate-100" />
          <span>Restoring Nexus AI session...</span>
        </div>
      ) : !authenticated ? (
        <AuthPage
          error={authError}
          submitting={loggingIn || registering}
          onLogin={signIn}
          onRegister={registerAccount}
        />
      ) : (
        <AppShell user={user} onSignOut={signOut} />
      )}
    </ToastProvider>
  );
}

export default App;