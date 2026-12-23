import { useEffect, useRef, useState, type FormEvent } from "react";
import nexusLogo from "@/assets/nexus-logo.svg";
import { ApiError } from "@/libs/api/client";
import { listModels, type ModelResponse } from "@/features/models";
import { Composer } from "../components/Composer";
import { InterruptCard } from "../components/InterruptCard";
import { MessageBubble } from "../components/MessageBubble";
import { useChatThread, type SavedThreadSummary } from "../hooks/useChatThread";

export type { SavedThreadSummary };

interface ChatHitlWorkspaceProps {
  sidebarOpen?: boolean;
  onOpenSidebar?: () => void;
  initialThreadId?: string;
  onThreadSaved?: (summary: SavedThreadSummary) => void;
  sseEnabled: boolean;
}

const STARTER_PROMPTS = [
  "Summarize the architecture of Nexus AI in 3 bullet points",
  "Write a Python async FastAPI health check endpoint",
  "Explain how LangGraph Human-in-the-Loop checkpoints work",
  "Help me debug a SQLAlchemy async session issue",
];

export function ChatHitlWorkspace({
  sidebarOpen = true,
  onOpenSidebar,
  initialThreadId,
  onThreadSaved,
  sseEnabled,
}: ChatHitlWorkspaceProps) {
  const [models, setModels] = useState<ModelResponse[]>([]);
  const [selectedModelId, setSelectedModelId] = useState<string>("");
  const [loadingModels, setLoadingModels] = useState<boolean>(true);
  const [modelError, setModelError] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const {
    threadId,
    messages,
    input,
    setInput,
    interrupt,
    loading,
    error,
    lastFailedPrompt,
    canStop,
    submitPrompt,
    handleStopStreaming,
    handleDecision,
  } = useChatThread({
    initialThreadId,
    modelId: selectedModelId,
    streamEnabled: sseEnabled,
    onThreadSaved,
  });

  useEffect(() => {
    let active = true;
    listModels()
      .then((items) => {
        if (!active) return;
        const activeModels = items.filter((m) => m.is_active);
        setModels(activeModels);
        if (activeModels.length > 0) {
          setSelectedModelId((prev) => prev || activeModels[0].id);
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setModelError(err instanceof ApiError ? err.message : "Failed to load registered models");
      })
      .finally(() => {
        if (active) setLoadingModels(false);
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, interrupt, error, modelError, loading]);

  const handleSend = (e: FormEvent) => {
    e.preventDefault();
    void submitPrompt(input);
  };

  const combinedError = error ?? modelError;
  const hasStreamingMessage = messages.some((m) => m.isStreaming);
  const showPendingThinking = loading && !hasStreamingMessage;

  return (
    <div className="flex h-full flex-col bg-white dark:bg-slate-950">
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-100 px-4 dark:border-slate-800">
        <div className="flex items-center gap-2">
          {!sidebarOpen && onOpenSidebar && (
            <button
              type="button"
              onClick={onOpenSidebar}
              title="Open sidebar"
              className="rounded-lg p-2 text-slate-500 transition hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
            >
              ☰
            </button>
          )}

          <select
            aria-label="Select Model"
            value={selectedModelId}
            disabled={loadingModels || models.length === 0 || Boolean(threadId)}
            onChange={(e) => setSelectedModelId(e.target.value)}
            className="cursor-pointer rounded-xl bg-transparent px-3 py-1.5 text-sm font-semibold text-slate-800 transition hover:bg-slate-100 focus:outline-none disabled:cursor-default disabled:opacity-75 dark:text-slate-100 dark:hover:bg-slate-800"
          >
            {loadingModels ? (
              <option value="">Loading models...</option>
            ) : models.length === 0 ? (
              <option value="">No registered models</option>
            ) : (
              models.map((m) => (
                <option key={m.id} value={m.id} className="dark:bg-slate-900">
                  {m.display_name}
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex items-center gap-3 text-xs text-slate-400">
          {threadId && <span className="hidden sm:inline">Thread {threadId.slice(0, 8)}</span>}
        </div>
      </header>

      <div className="flex-1 overflow-y-auto px-4">
        <div className="mx-auto flex max-w-3xl flex-col gap-6 py-6">
          {messages.length === 0 ? (
            <div className="animate-msg-enter flex min-h-[55vh] flex-col items-center justify-center text-center">
              <img
                src={nexusLogo}
                alt="Nexus AI"
                className="mb-3 h-11 w-11 rounded-2xl shadow-xs"
              />
              <h2 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
                What can I help with?
              </h2>
              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                Powered by Nexus AI Orchestrator &amp; OpenRouter
              </p>

              <div className="mt-8 grid w-full max-w-2xl gap-2.5 sm:grid-cols-2">
                {STARTER_PROMPTS.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    disabled={loading}
                    onClick={() => void submitPrompt(suggestion)}
                    className="rounded-2xl border border-slate-200 p-3.5 text-left text-xs leading-relaxed text-slate-700 transition duration-150 hover:-translate-y-0.5 hover:border-slate-300 hover:bg-slate-50 hover:shadow-2xs disabled:opacity-50 dark:border-slate-800 dark:text-slate-300 dark:hover:border-slate-700 dark:hover:bg-slate-900"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => <MessageBubble key={m.id} message={m} />)
          )}

          {showPendingThinking && (
            <div className="animate-msg-enter flex items-start gap-3.5">
              <img
                src={nexusLogo}
                alt="Nexus AI"
                className="mt-0.5 h-7 w-7 shrink-0 rounded-lg"
              />
              <div className="flex items-center gap-1.5 rounded-2xl bg-slate-100 px-4 py-3 dark:bg-slate-800">
                <span className="h-2 w-2 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.3s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.15s]" />
                <span className="h-2 w-2 animate-bounce rounded-full bg-slate-400" />
              </div>
            </div>
          )}

          {combinedError && (
            <div className="animate-msg-enter flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
              <span>{combinedError}</span>
              {lastFailedPrompt && !modelError && (
                <button
                  type="button"
                  onClick={() => void submitPrompt(lastFailedPrompt, true)}
                  className="shrink-0 rounded-lg border border-red-300 bg-white px-3 py-1 text-xs font-medium text-red-700 hover:bg-red-100 dark:border-red-800 dark:bg-red-950 dark:text-red-200 dark:hover:bg-red-900"
                >
                  Retry
                </button>
              )}
            </div>
          )}

          {interrupt && (
            <InterruptCard
              interrupt={interrupt}
              loading={loading}
              onDecision={(approved) => void handleDecision(approved)}
            />
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      <Composer
        value={input}
        loading={loading}
        disabled={loading || Boolean(interrupt)}
        canStop={canStop}
        onChange={setInput}
        onSubmit={handleSend}
        onStop={handleStopStreaming}
      />
    </div>
  );
}