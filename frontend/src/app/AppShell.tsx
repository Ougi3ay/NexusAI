import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import nexusLogo from "@/assets/nexus-logo.svg";
import { Badge, Button, Card, Input, useToast } from "@/components/ui";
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
const MESSAGE_TIMINGS_KEY = "nexusai.message_timings.v1";
const LATEST_TIMING_PREFIX = "nexusai.latest_timing.";

function loadSavedThreads(): SavedThreadSummary[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(THREAD_HISTORY_KEY);
    return raw ? (JSON.parse(raw) as SavedThreadSummary[]) : [];
  } catch {
    return [];
  }
}

function loadSsePreference(): boolean {
  if (typeof window === "undefined") return true;
  try {
    const raw = window.localStorage.getItem(SSE_PREF_KEY);
    return raw === null ? true : raw === "true";
  } catch {
    return true;
  }
}

function cleanupThreadStorage(threadId: string): void {
  if (typeof window === "undefined") return;
  const msgKey = `nexus_thread_msgs_${threadId}`;
  try {
    const rawMsgs = window.localStorage.getItem(msgKey);
    if (rawMsgs) {
      const parsedMsgs = JSON.parse(rawMsgs) as Array<{ id?: string }>;
      const idsToDrop = new Set(
        parsedMsgs.map((m) => m.id).filter((id): id is string => Boolean(id)),
      );
      if (idsToDrop.size > 0) {
        const rawTimings = window.localStorage.getItem(MESSAGE_TIMINGS_KEY);
        if (rawTimings) {
          const timings = JSON.parse(rawTimings) as Record<string, unknown>;
          for (const id of idsToDrop) {
            delete timings[id];
          }
          window.localStorage.setItem(MESSAGE_TIMINGS_KEY, JSON.stringify(timings));
        }
      }
    }
    window.localStorage.removeItem(msgKey);
  } catch {
    // Ignore storage errors
  }

  try {
    window.sessionStorage.removeItem(`${LATEST_TIMING_PREFIX}${threadId}`);
  } catch {
    // Ignore storage errors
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
  const [threadFilter, setThreadFilter] = useState("");
  const [threads, setThreads] = useState<SavedThreadSummary[]>(loadSavedThreads);
  const [activeThreadId, setActiveThreadId] = useState<string | undefined>(undefined);
  const [newChatCounter, setNewChatCounter] = useState(0);
  const [sseEnabled, setSseEnabled] = useState<boolean>(loadSsePreference);
  const [theme, setTheme] = useState<ThemeMode>(loadThemeMode);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const profileMenuRef = useRef<HTMLDivElement>(null);

  const { toast } = useToast();

  const handleToggleSse = useCallback(
    (next: boolean) => {
      setSseEnabled(next);
      try {
        window.localStorage.setItem(SSE_PREF_KEY, String(next));
      } catch {
        // Ignore storage quota errors
      }
      toast({
        tone: "neutral",
        title: next ? "SSE streaming enabled" : "Switched to sync mode",
      });
    },
    [toast],
  );

  const handleSelectTheme = useCallback(
    (next: ThemeMode) => {
      setTheme(next);
      try {
        window.localStorage.setItem("nexus_theme_v1", next);
      } catch {
        // Ignore storage quota errors
      }
      applyThemeToDom(next);
      toast({
        tone: "neutral",
        title: `Theme set to ${next}`,
      });
    },
    [toast],
  );

  const handleUpsertThread = useCallback((summary: SavedThreadSummary) => {
    setThreads((prev) => {
      const next = [summary, ...prev.filter((t) => t.id !== summary.id)].slice(0, 30);
      try {
        window.localStorage.setItem(THREAD_HISTORY_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
    setActiveThreadId(summary.id);
  }, []);

  const handleDeleteThread = useCallback(
    (id: string) => {
      cleanupThreadStorage(id);
      setThreads((prev) => {
        const next = prev.filter((t) => t.id !== id);
        try {
          window.localStorage.setItem(THREAD_HISTORY_KEY, JSON.stringify(next));
        } catch {
          // Ignore storage quota errors
        }
        return next;
      });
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

  const filteredThreads = useMemo(() => {
    const q = threadFilter.trim().toLowerCase();
    if (!q) return threads;
    return threads.filter((t) => t?.title?.toLowerCase().includes(q));
  }, [threadFilter, threads]);

  const activeSettingsNav = SETTINGS_NAV_ITEMS.find((item) => item.id === settingsSection);
  const userInitial = user?.email?.[0]?.toUpperCase() ?? "N";

  return (
    <div className="flex h-screen overflow-hidden bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {sidebarOpen && (
        <aside className="flex w-64 shrink-0 flex-col bg-slate-50/80 dark:bg-slate-900/60">
          <div className="flex items-center justify-between px-3 pt-3 pb-1">
            <button
              type="button"
              onClick={handleStartNewChat}
              className="flex items-center gap-2 rounded-lg px-1.5 py-1 text-left transition hover:bg-slate-200/60 dark:hover:bg-slate-800/70"
            >
              <img src={nexusLogo} alt="Nexus AI" className="h-6 w-6 shrink-0 rounded-md" />
              <span className="text-sm font-semibold tracking-tight">Nexus AI</span>
            </button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setSidebarOpen(false)}
              title="Collapse sidebar"
              aria-label="Collapse sidebar"
            >
              ☰
            </Button>
          </div>

          <div className="space-y-2 px-3 py-2">
            <button
              type="button"
              onClick={handleStartNewChat}
              className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-sm font-medium text-slate-800 transition hover:bg-slate-200/70 dark:text-slate-100 dark:hover:bg-slate-800/80"
            >
              <span>New chat</span>
              <span className="text-[11px] text-slate-400 dark:text-slate-500">⌘K</span>
            </button>

            {threads.length > 3 && (
              <Input
                type="search"
                value={threadFilter}
                onChange={(e) => setThreadFilter(e.target.value)}
                placeholder="Search threads"
                aria-label="Search threads"
                className="rounded-xl bg-slate-200/50 px-3 py-1.5 text-xs dark:bg-slate-800/70"
              />
            )}
          </div>

          <div className="flex-1 overflow-y-auto px-2.5 pt-2">
            <div className="px-2.5 pb-1.5 text-[11px] font-medium text-slate-400 dark:text-slate-500">
              Chats
            </div>
            {filteredThreads.length === 0 ? (
              <p className="px-2.5 py-2 text-xs text-slate-400 dark:text-slate-500">
                {threads.length === 0 ? "No conversations yet" : "No matches"}
              </p>
            ) : (
              <div className="flex flex-col gap-0.5">
                {filteredThreads.map((t) => {
                  const isActive = view === "chat" && activeThreadId === t.id;
                  return (
                    <div
                      key={t.id}
                      className={`group flex items-center gap-1 rounded-xl px-2.5 py-2 transition ${
                        isActive
                          ? "bg-slate-200/80 text-slate-900 dark:bg-slate-800/90 dark:text-slate-100"
                          : "text-slate-600 hover:bg-slate-200/45 dark:text-slate-400 dark:hover:bg-slate-800/50"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setView("chat");
                          setActiveThreadId(t.id);
                        }}
                        className={`min-w-0 flex-1 truncate text-left text-[13px] ${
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
                        aria-label="Delete thread"
                        className="rounded-md px-1.5 py-0.5 text-xs text-slate-400 opacity-0 transition hover:bg-slate-300/60 hover:text-rose-600 group-hover:opacity-100 dark:hover:bg-slate-700 dark:hover:text-rose-400"
                      >
                        ×
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div ref={profileMenuRef} className="relative p-2.5">
            {profileMenuOpen && (
              <div
                role="menu"
                className="absolute right-2.5 bottom-full left-2.5 mb-2 rounded-2xl border border-slate-200/90 bg-white p-1.5 shadow-lg dark:border-slate-800 dark:bg-slate-900"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => openSettings("account")}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-slate-700 transition hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  Settings
                </button>
                <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setProfileMenuOpen(false);
                    toast({ tone: "neutral", title: "Signed out" });
                    void onSignOut();
                  }}
                  className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium text-rose-600 transition hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
                >
                  Sign Out
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => setProfileMenuOpen((prev) => !prev)}
              aria-expanded={profileMenuOpen}
              aria-haspopup="menu"
              className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition hover:bg-slate-200/60 dark:hover:bg-slate-800/80"
            >
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
                {userInitial}
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-medium text-slate-800 dark:text-slate-100">
                  {user?.email ?? "Nexus AI"}
                </div>
              </div>
              <span className="text-xs text-slate-400">{profileMenuOpen ? "▾" : "▴"}</span>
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
            conversationId={activeThreadId}
            onThreadSaved={handleUpsertThread}
            sseEnabled={sseEnabled}
          />
        ) : (
          <div className="flex flex-1 flex-col overflow-hidden bg-slate-50 dark:bg-slate-950">
            <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center gap-3">
                {!sidebarOpen && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setSidebarOpen(true)}
                    title="Open sidebar"
                    aria-label="Open sidebar"
                  >
                    ☰
                  </Button>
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
              <Button size="sm" variant="secondary" onClick={() => setView("chat")}>
                ← Back to chat
              </Button>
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
                    <Card>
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
                          <dd>
                            <Badge tone="neutral" className="uppercase">
                              {user?.role ?? "—"}
                            </Badge>
                          </dd>
                        </div>
                      </dl>
                    </Card>

                    <Card>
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
                    </Card>

                    <Card>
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
                    </Card>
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