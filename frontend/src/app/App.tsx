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

  if (checkingSession) {
    return (
      <div className="flex h-screen flex-col items-center justify-center gap-3 bg-white text-sm text-slate-500">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-200 border-t-slate-900" />
        <span>Restoring Nexus AI session...</span>
      </div>
    );
  }

  if (!authenticated) {
    return (
      <AuthPage
        error={authError}
        submitting={loggingIn || registering}
        onLogin={signIn}
        onRegister={registerAccount}
      />
    );
  }

  return <AppShell user={user} onSignOut={signOut} />;
}

export default App;