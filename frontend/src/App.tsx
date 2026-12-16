import { useEffect, useState, type FormEvent } from "react";
import { login, refreshSession } from "./api/auth";
import { ApiError, setAccessToken } from "./api/client";
import { ChatHitlWorkspace, type SavedThreadSummary } from "./components/ChatHitlWorkspace";
import { ModelsAndKeysWorkspace } from "./components/ModelsAndKeysWorkspace";
import { RagCitationsWorkspace } from "./components/RagCitationsWorkspace";
import { ToolSandboxRunner } from "./components/ToolSandboxRunner";
import { TrainingAndEvalsDashboard } from "./components/TrainingAndEvalsDashboard";

type ActiveTab = "agent" | "rag" | "tools" | "models" | "training";

const THREAD_HISTORY_KEY = "nexus_chat_threads_v1";

export function App() {
  const [authenticated, setAuthenticated] = useState(false);
  const [checkingSession, setCheckingSession] = useState(true);
  const [activeTab, setActiveTab] = useState<ActiveTab>("agent");
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const [threads, setThreads] = useState<SavedThreadSummary[]>(() => {
    try {
      const raw = localStorage.getItem(THREAD_HISTORY_KEY);
      return raw ? (JSON.parse(raw) as SavedThreadSummary[]) : [];
    } catch {
      return [];
    }
  });
  const [activeThreadId, setActiveThreadId] = useState<string | undefined>(undefined);
  const [newChatCounter, setNewChatCounter] = useState(0);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [loggingIn, setLoggingIn] = useState(false);

  useEffect(() => {
    refreshSession()
      .then(() => setAuthenticated(true))
      .catch(() => setAuthenticated(false))
      .finally(() => setCheckingSession(false));
  }, []);

  const handleUpsertThread = (summary: SavedThreadSummary) => {
    setThreads((prev) => {
      const next = [summary, ...prev.filter((t) => t.id !== summary.id)].slice(0, 30);
      localStorage.setItem(THREAD_HISTORY_KEY, JSON.stringify(next));
      return next;
    });
    setActiveThreadId(summary.id);
  };

  const handleStartNewChat = () => {
    setActiveTab("agent");
    setActiveThreadId(undefined);
    setNewChatCounter((c) => c + 1);
  };

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    if (loggingIn) return;
    setAuthError(null);
    setLoggingIn(true);

    try {
      await login({ email: email.trim(), password });
      setAuthenticated(true);
    } catch (err) {
      setAuthError(err instanceof ApiError ? err.message : "Authentication failed");
    } finally {
      setLoggingIn(false);
    }
  };

  if (checkingSession) {
    return (
      <div className="flex h-screen items-center justify-center bg-white text-sm text-slate-500">
        Restoring Nexus AI session...
      </div>
    );
  }

  if (!authenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
        <form
          onSubmit={handleLogin}
          className="flex w-full max-w-sm flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-7 shadow-sm"
        >
          <div>
            <h1 className="text-xl font-semibold text-slate-900">Sign in to Nexus AI</h1>
            <p className="mt-1 text-xs text-slate-500">
              Connects to your FastAPI backend at <code>/api/v1</code>.
            </p>
          </div>

          {authError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {authError}
            </div>
          )}

          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email address"
            className="rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-slate-900 focus:outline-none"
            required
          />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            className="rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-slate-900 focus:outline-none"
            required
          />
          <button
            type="submit"
            disabled={loggingIn}
            className="rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {loggingIn ? "Signing in..." : "Sign In"}
          </button>
        </form>
      </div>
    );
  }

  const navItems: Array<{ id: ActiveTab; label: string }> = [
    { id: "agent", label: "Chat & HITL" },
    { id: "rag", label: "RAG & Citations" },
    { id: "tools", label: "Tool Sandbox" },
    { id: "models", label: "Models & Keys" },
    { id: "training", label: "Fine-Tuning & Evals" },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-white text-slate-900">
      {/* Left Sidebar (ChatGPT-style) */}
      {sidebarOpen && (
        <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-50/90">
          <div className="flex items-center justify-between p-3">
            <button
              type="button"
              onClick={handleStartNewChat}
              className="flex flex-1 items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-800 shadow-2xs transition hover:bg-slate-100"
            >
              <span>+ New chat</span>
              <span className="text-xs text-slate-400">⌘K</span>
            </button>
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              title="Collapse sidebar"
              className="ml-2 rounded-lg p-2 text-slate-500 hover:bg-slate-200/70"
            >
              ☰
            </button>
          </div>

          {/* Workspace Switcher */}
          <div className="px-3 pb-2">
            <div className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
              Workspaces
            </div>
            <nav className="flex flex-col gap-0.5">
              {navItems.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`flex items-center rounded-lg px-2.5 py-2 text-left text-sm transition ${
                    activeTab === item.id
                      ? "bg-slate-200/80 font-medium text-slate-900"
                      : "text-slate-600 hover:bg-slate-200/50"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </nav>
          </div>

          {/* Recent Threads */}
          <div className="flex-1 overflow-y-auto px-3 pt-2">
            <div className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
              Recent Threads
            </div>
            {threads.length === 0 ? (
              <p className="px-2 py-2 text-xs text-slate-400">No conversations yet.</p>
            ) : (
              <div className="flex flex-col gap-0.5">
                {threads.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => {
                      setActiveTab("agent");
                      setActiveThreadId(t.id);
                    }}
                    className={`truncate rounded-lg px-2.5 py-2 text-left text-xs transition ${
                      activeTab === "agent" && activeThreadId === t.id
                        ? "bg-slate-200/80 font-medium text-slate-900"
                        : "text-slate-600 hover:bg-slate-200/50"
                    }`}
                    title={t.title}
                  >
                    {t.title}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Sidebar Footer */}
          <div className="flex items-center justify-between border-t border-slate-200 p-3">
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                N
              </div>
              <span className="text-xs font-semibold text-slate-800">Nexus AI</span>
            </div>
            <button
              type="button"
              onClick={() => {
                setAccessToken(null);
                setAuthenticated(false);
              }}
              className="rounded-lg px-2.5 py-1 text-xs font-medium text-slate-500 hover:bg-slate-200/70 hover:text-slate-800"
            >
              Sign Out
            </button>
          </div>
        </aside>
      )}

      {/* Main Content Area */}
      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {activeTab === "agent" && (
          <ChatHitlWorkspace
            key={newChatCounter}
            sidebarOpen={sidebarOpen}
            onOpenSidebar={() => setSidebarOpen(true)}
            initialThreadId={activeThreadId}
            onThreadSaved={handleUpsertThread}
          />
        )}
        {activeTab !== "agent" && (
          <div className="flex-1 overflow-y-auto bg-slate-50">
            {!sidebarOpen && (
              <div className="border-b bg-white px-4 py-2.5">
                <button
                  type="button"
                  onClick={() => setSidebarOpen(true)}
                  className="rounded-lg border px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50"
                >
                  ☰ Menu
                </button>
              </div>
            )}
            {activeTab === "rag" && <RagCitationsWorkspace />}
            {activeTab === "tools" && <ToolSandboxRunner />}
            {activeTab === "models" && <ModelsAndKeysWorkspace />}
            {activeTab === "training" && <TrainingAndEvalsDashboard />}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;