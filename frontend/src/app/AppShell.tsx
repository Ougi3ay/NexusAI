import { useCallback, useEffect, useRef, useState } from "react";
import nexusLogo from "@/assets/nexus-logo.svg";
import type { UserResponse } from "@/features/auth";
import { ChatHitlWorkspace, type SavedThreadSummary } from "@/features/chat";
import { ModelsAndKeysWorkspace } from "@/features/models";
import { RagCitationsWorkspace } from "@/features/rag";
import { ToolSandboxRunner } from "@/features/tools";
import { TrainingAndEvalsDashboard } from "@/features/training";
import { applyThemeToDom, loadThemeMode, type ThemeMode } from "@/libs/theme/useTheme";
import { SETTINGS_NAV_ITEMS, type SettingsSection } from "./routes";

const THREAD_HISTORY_KEY = "nexus_chat_threads_v1";
const SSE_PREF_KEY = "nexus_chat_sse_enabled_v1";

function loadSavedThreads(): SavedThreadSummary[] {
  try {
    const raw = localStorage.getItem(THREAD_HISTORY_KEY);
    return raw ? (JSON.parse(raw) as SavedThreadSummary[]) : [];
  } catch {
    return [];
  }
}

function loadSsePreference(): boolean {
  try {
    const raw = localStorage.getItem(SSE_PREF_KEY);
    return raw === null ? true : raw === "true";
  } catch {
    return true;
  }
}

interface AppShellProps {
  user?: UserResponse | null;
  onSignOut: () => Promise<void> | void;
}

export function AppShell({ user, onSignOut }: AppShellProps) {
  const [view, setView] = useState<"chat" | "settings">("chat");
  const [settingsSection, setSettingsSection] = useState<SettingsSection>("account");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [threads, setThreads] = useState<SavedThreadSummary[]>(loadSavedThreads);
  const [activeThreadId, setActiveThreadId] = useState<string | undefined>(undefined);
  const [newChatCounter, setNewChatCounter] = useState(0);
  const [sseEnabled, setSseEnabled] = useState<boolean>(loadSsePreference);
  const [theme, setTheme] = useState<ThemeMode>(loadThemeMode);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const profileMenuRef = useRef<HTMLDivElement>(null);

  const handleToggleSse = useCallback((next: boolean) => {
    setSseEnabled(next);
    try {
      localStorage.setItem(SSE_PREF_KEY, String(next));
    } catch {
      // Ignore storage quota errors
    }
  }, []);

  const handleSelectTheme = useCallback((next: ThemeMode) => {
    setTheme(next);
    try {
      localStorage.setItem("nexus_theme_v1", next);
    } catch {
      // Ignore storage quota errors
    }
    applyThemeToDom(next);
  }, []);

  const handleUpsertThread = useCallback((summary: SavedThreadSummary) => {
    setThreads((prev) => {
      const next = [summary, ...prev.filter((t) => t.id !== summary.id)].slice(0, 30);
      localStorage.setItem(THREAD_HISTORY_KEY, JSON.stringify(next));
      return next;
    });
    setActiveThreadId(summary.id);
  }, []);

  const handleDeleteThread = useCallback(
    (id: string) => {
      setThreads((prev) => {
        const next = prev.filter((t) => t.id !== id);
        localStorage.setItem(THREAD_HISTORY_KEY, JSON.stringify(next));
        return next;
      });
      localStorage.removeItem(`nexus_thread_msgs_${id}`);
      if (activeThreadId === id) {
        setActiveThreadId(undefined);
        setNewChatCounter((c) => c + 1);
      }
    },
    [activeThreadId],
  );

  const handleStartNewChat = useCallback(() => {
    setView("chat");
    setActiveThreadId(undefined);
    setNewChatCounter((c) => c + 1);
  }, []);

  const openSettings = useCallback((section: SettingsSection = "account") => {
    setSettingsSection(section);
    setView("settings");
    setProfileMenuOpen(false);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        handleStartNewChat();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleStartNewChat]);

  useEffect(() => {
    if (!profileMenuOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (profileMenuRef.current && !profileMenuRef.current.contains(e.target as Node)) {
        setProfileMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [profileMenuOpen]);

  const activeSettingsNav = SETTINGS_NAV_ITEMS.find((item) => item.id === settingsSection);
  const userInitial = user?.email?.[0]?.toUpperCase() ?? "N";

  return (
    <div className="flex h-screen overflow-hidden bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {sidebarOpen && (
        <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-50/90 dark:border-slate-800 dark:bg-slate-900/90">
          <div className="flex items-center justify-between px-3 pt-3 pb-1">
            <div className="flex items-center gap-2.5">
              <img
                src={nexusLogo}
                alt="Nexus AI"
                className="h-7 w-7 shrink-0 rounded-lg"
              />
              <span className="text-sm font-semibold tracking-tight text-slate-900 dark:text-slate-100">
                Nexus AI
              </span>
            </div>
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              title="Collapse sidebar"
              className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-200/70 dark:text-slate-400 dark:hover:bg-slate-800"
            >
              ☰
            </button>
          </div>

          <div className="p-3">
            <button
              type="button"
              onClick={handleStartNewChat}
              className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-800 shadow-2xs transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              <span>+ New chat</span>
              <span className="text-xs text-slate-400 dark:text-slate-500">⌘K</span>
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-3 pt-1">
            <div className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-slate-400 uppercase dark:text-slate-500">
              Recent Threads
            </div>
            {threads.length === 0 ? (
              <p className="px-2 py-2 text-xs text-slate-400 dark:text-slate-500">
                No conversations yet.
              </p>
            ) : (
              <div className="flex flex-col gap-0.5">
                {threads.map((t) => {
                  const isActive = view === "chat" && activeThreadId === t.id;
                  return (
                    <div
                      key={t.id}
                      className={`group flex items-center gap-1 rounded-lg px-2.5 py-1.5 transition ${
                        isActive
                          ? "bg-slate-200/80 text-slate-900 dark:bg-slate-800 dark:text-slate-100"
                          : "text-slate-600 hover:bg-slate-200/50 dark:text-slate-400 dark:hover:bg-slate-800/70"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setView("chat");
                          setActiveThreadId(t.id);
                        }}
                        className={`min-w-0 flex-1 truncate text-left text-xs ${
                          isActive ? "font-medium" : ""
                        }`}
                        title={t.title}
                      >
                        {t.title}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteThread(t.id)}
                        title="Delete thread"
                        className="rounded px-1 text-[11px] text-slate-400 opacity-0 transition hover:bg-slate-300/60 hover:text-red-600 group-hover:opacity-100 dark:hover:bg-slate-700 dark:hover:text-red-400"
                      >
                        ×
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div
            ref={profileMenuRef}
            className="relative border-t border-slate-200 p-2 dark:border-slate-800"
          >
            {profileMenuOpen && (
              <div
                role="menu"
                className="absolute right-2 bottom-full left-2 mb-2 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg dark:border-slate-700 dark:bg-slate-900"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => openSettings("account")}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium text-slate-700 transition hover:bg-slate-100 hover:text-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 dark:hover:text-white"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-4 w-4 text-slate-500 dark:text-slate-400"
                    aria-hidden="true"
                  >
                    <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
                    <circle cx="12" cy="12" r="3" />
                  </svg>
                  Settings
                </button>

                <div className="my-1 border-t border-slate-100 dark:border-slate-800" />

                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setProfileMenuOpen(false);
                    void onSignOut();
                  }}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium text-red-600 transition hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/50"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-4 w-4"
                    aria-hidden="true"
                  >
                    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                    <polyline points="16 17 21 12 16 7" />
                    <line x1="21" x2="9" y1="12" y2="12" />
                  </svg>
                  Sign Out
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => setProfileMenuOpen((prev) => !prev)}
              aria-expanded={profileMenuOpen}
              aria-haspopup="menu"
              className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition hover:bg-slate-200/60 dark:hover:bg-slate-800"
            >
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
                {userInitial}
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-semibold text-slate-800 dark:text-slate-100">
                  {user?.email ?? "Nexus AI"}
                </div>
                {user?.role && (
                  <div className="text-[10px] tracking-wide text-slate-400 uppercase dark:text-slate-500">
                    {user.role}
                  </div>
                )}
              </div>
              <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className={`h-4 w-4 shrink-0 text-slate-400 transition ${
                  profileMenuOpen ? "rotate-180" : ""
                }`}
                aria-hidden="true"
              >
                <path d="m18 15-6-6-6 6" />
              </svg>
            </button>
          </div>
        </aside>
      )}

      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {view === "chat" ? (
          <ChatHitlWorkspace
            key={newChatCounter}
            sidebarOpen={sidebarOpen}
            onOpenSidebar={() => setSidebarOpen(true)}
            initialThreadId={activeThreadId}
            onThreadSaved={handleUpsertThread}
            sseEnabled={sseEnabled}
          />
        ) : (
          <div className="flex flex-1 flex-col overflow-hidden bg-slate-50 dark:bg-slate-950">
            <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center gap-3">
                {!sidebarOpen && (
                  <button
                    type="button"
                    onClick={() => setSidebarOpen(true)}
                    title="Open sidebar"
                    className="rounded-lg p-2 text-slate-500 transition hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
                  >
                    ☰
                  </button>
                )}
                <div>
                  <h1 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    Settings · {activeSettingsNav?.label}
                  </h1>
                  {activeSettingsNav?.description && (
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      {activeSettingsNav.description}
                    </p>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setView("chat")}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                ← Back to chat
              </button>
            </header>

            <div className="flex min-h-0 flex-1 overflow-hidden">
              <nav
                aria-label="Settings sections"
                className="flex w-56 shrink-0 flex-col gap-0.5 border-r border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900"
              >
                {SETTINGS_NAV_ITEMS.map((item) => {
                  const isActive = settingsSection === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setSettingsSection(item.id)}
                      className={`flex flex-col rounded-lg px-3 py-2 text-left transition ${
                        isActive
                          ? "bg-slate-100 text-slate-900 dark:bg-slate-800 dark:text-slate-100"
                          : "text-slate-600 hover:bg-slate-50 dark:text-slate-400 dark:hover:bg-slate-800/60"
                      }`}
                    >
                      <span className={`text-xs ${isActive ? "font-semibold" : "font-medium"}`}>
                        {item.label}
                      </span>
                      <span className="text-[11px] text-slate-400 dark:text-slate-500">
                        {item.description}
                      </span>
                    </button>
                  );
                })}
              </nav>

              <div className="flex-1 overflow-y-auto">
                {settingsSection === "account" && (
                  <div className="mx-auto max-w-2xl space-y-6 p-6">
                    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
                      <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        Account
                      </h2>
                      <dl className="mt-3 space-y-2 text-xs">
                        <div className="flex items-center justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
                          <dt className="text-slate-500 dark:text-slate-400">Email</dt>
                          <dd className="font-medium text-slate-900 dark:text-slate-100">
                            {user?.email ?? "—"}
                          </dd>
                        </div>
                        <div className="flex items-center justify-between">
                          <dt className="text-slate-500 dark:text-slate-400">Role</dt>
                          <dd className="font-medium text-slate-900 uppercase dark:text-slate-100">
                            {user?.role ?? "—"}
                          </dd>
                        </div>
                      </dl>
                    </section>

                    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
                      <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        Chat Preferences
                      </h2>
                      <div className="mt-3 flex items-center justify-between gap-4">
                        <div>
                          <div className="text-xs font-medium text-slate-900 dark:text-slate-100">
                            Stream responses (SSE)
                          </div>
                          <p className="text-[11px] text-slate-500 dark:text-slate-400">
                            Show assistant tokens as they arrive via Server-Sent Events.
                          </p>
                        </div>
                        <button
                          type="button"
                          role="switch"
                          aria-checked={sseEnabled}
                          onClick={() => handleToggleSse(!sseEnabled)}
                          className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full transition-colors ${
                            sseEnabled
                              ? "bg-slate-900 dark:bg-slate-100"
                              : "bg-slate-200 dark:bg-slate-700"
                          }`}
                        >
                          <span
                            className={`inline-block h-3.5 w-3.5 transform rounded-full transition-transform ${
                              sseEnabled
                                ? "translate-x-4.5 bg-white dark:bg-slate-900"
                                : "translate-x-1 bg-white dark:bg-slate-300"
                            }`}
                          />
                        </button>
                      </div>
                    </section>

                    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs dark:border-slate-800 dark:bg-slate-900">
                      <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        Appearance
                      </h2>
                      <div className="mt-3 flex items-center justify-between gap-4">
                        <div>
                          <div className="text-xs font-medium text-slate-900 dark:text-slate-100">
                            Theme
                          </div>
                          <p className="text-[11px] text-slate-500 dark:text-slate-400">
                            Choose System, Light, or Dark mode.
                          </p>
                        </div>
                        <div className="inline-flex rounded-xl bg-slate-100 p-1 text-xs font-medium dark:bg-slate-800">
                          {(["system", "light", "dark"] as const).map((option) => (
                            <button
                              key={option}
                              type="button"
                              onClick={() => handleSelectTheme(option)}
                              className={`rounded-lg px-2.5 py-1 capitalize transition ${
                                theme === option
                                  ? "bg-white text-slate-900 shadow-2xs dark:bg-slate-950 dark:text-slate-100"
                                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                              }`}
                            >
                              {option}
                            </button>
                          ))}
                        </div>
                      </div>
                    </section>
                  </div>
                )}
                {settingsSection === "models" && <ModelsAndKeysWorkspace />}
                {settingsSection === "rag" && <RagCitationsWorkspace />}
                {settingsSection === "tools" && <ToolSandboxRunner />}
                {settingsSection === "training" && <TrainingAndEvalsDashboard />}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}