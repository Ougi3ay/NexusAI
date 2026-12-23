import React, { useEffect, useMemo, useRef, useState } from "react";
import Prism from "prismjs";
import "prismjs/themes/prism-okaidia.css";
import { Badge, Button, Select, useToast } from "@/components/ui";
import { Composer } from "../components/Composer";
import { MessageBubble } from "../components/MessageBubble";
import { useChatModels } from "../hooks/useChatModels";
import { useChatThread, type SavedThreadSummary } from "../hooks/useChatThread";

const MODEL_PREF_PREFIX = "nexusai.conv_model.";
const DEFAULT_MODEL_PREF_KEY = "nexusai.default_model_id";

const STARTER_PROMPTS = [
  {
    title: "Compare concurrency",
    prompt: "Explain asyncio.gather vs asyncio.TaskGroup in 3 bullets with a Python 3.12 example.",
  },
  {
    title: "Rate limiter",
    prompt: "Write a FastAPI sliding-window rate limiter dependency with one-sentence race condition.",
  },
];

function loadModelPreference(conversationId?: string | null): string | null {
  try {
    if (conversationId) {
      const perConv = window.localStorage.getItem(`${MODEL_PREF_PREFIX}${conversationId}`);
      if (perConv) return perConv;
    }
    return window.localStorage.getItem(DEFAULT_MODEL_PREF_KEY);
  } catch {
    return null;
  }
}

function saveModelPreference(conversationId: string | null | undefined, modelId: string | null): void {
  try {
    if (conversationId) {
      if (modelId) {
        window.localStorage.setItem(`${MODEL_PREF_PREFIX}${conversationId}`, modelId);
      } else {
        window.localStorage.removeItem(`${MODEL_PREF_PREFIX}${conversationId}`);
      }
    }
    if (modelId) {
      window.localStorage.setItem(DEFAULT_MODEL_PREF_KEY, modelId);
    }
  } catch {
    // Ignore storage quota errors
  }
}

interface ChatHitlWorkspaceProps {
  conversationId?: string | null;
  modelId?: string | null;
  modelIdentifier?: string | null;
  maxTokens?: number;
  useStream?: boolean;
  useAgent?: boolean;
  sidebarOpen?: boolean;
  onOpenSidebar?: () => void;
  onThreadSaved?: (summary: SavedThreadSummary) => void;
  sseEnabled?: boolean;
}

export function ChatHitlWorkspace({
  conversationId,
  modelId = null,
  modelIdentifier = null,
  maxTokens = 8192,
  useStream = true,
  useAgent = true,
  sidebarOpen = true,
  onOpenSidebar,
  onThreadSaved,
  sseEnabled,
}: ChatHitlWorkspaceProps) {
  const [input, setInput] = useState("");
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);
  const [selectedModelId, setSelectedModelId] = useState<string | null>(
    () => modelId ?? loadModelPreference(conversationId),
  );
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const lastSavedRef = useRef<string | null>(null);
  const lastErrorToastRef = useRef<string | null>(null);

  const { toast } = useToast();
  const effectiveUseStream = sseEnabled ?? useStream;
  const { models, loadingModels } = useChatModels();

  const {
    threadId,
    messages,
    timingsByMessageId,
    streamingMessageId,
    statusText,
    error,
    sendPrompt,
    stopStreaming,
  } = useChatThread(conversationId);

  useEffect(() => {
    if (modelId) {
      setSelectedModelId(modelId);
      return;
    }
    setSelectedModelId(loadModelPreference(conversationId));
  }, [conversationId, modelId]);

  useEffect(() => {
    if (selectedModelId || models.length === 0) return;
    const fallback = models.find((m) => m.isDefault) ?? models[0];
    if (fallback) {
      setSelectedModelId(fallback.id);
    }
  }, [models, selectedModelId]);

  const selectedModel = useMemo(
    () => models.find((m) => m.id === selectedModelId) ?? null,
    [models, selectedModelId],
  );

  useEffect(() => {
    if (!onThreadSaved || !threadId) return;
    const key = `${threadId}:${messages.length}:${selectedModelId ?? ""}`;
    if (lastSavedRef.current === key) return;
    lastSavedRef.current = key;
    const firstUserMsg = messages.find((m) => m.role === "user")?.content.trim();
    onThreadSaved({
      id: threadId,
      title: firstUserMsg ? firstUserMsg.slice(0, 60) : `Thread ${threadId.slice(0, 8)}`,
      thread_id: threadId,
      model_id: selectedModelId,
    });
  }, [messages, onThreadSaved, selectedModelId, threadId]);

  useEffect(() => {
    Prism.highlightAll();
  }, [messages, streamingMessageId]);

  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;
    const distanceFromBottom =
      container.scrollHeight - container.scrollTop - container.clientHeight;
    if (distanceFromBottom < 180 || streamingMessageId) {
      bottomRef.current?.scrollIntoView({ behavior: streamingMessageId ? "auto" : "smooth" });
    }
  }, [messages, streamingMessageId]);

  useEffect(() => {
    if (!error) {
      lastErrorToastRef.current = null;
      return;
    }
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    const retryPrompt = lastUser?.content ?? null;
    if (retryPrompt) setLastFailedPrompt(retryPrompt);

    const toastKey = `${threadId ?? "new"}:${error}`;
    if (lastErrorToastRef.current !== toastKey) {
      lastErrorToastRef.current = toastKey;
      toast({
        tone: "danger",
        title: "Stream error",
        description: error,
        ...(retryPrompt
          ? {
              actionLabel: "Retry",
              onAction: () => {
                void dispatchPrompt(retryPrompt);
              },
            }
          : {}),
      });
    }
  }, [error, messages, threadId, toast]);

  const handleModelChange = (nextId: string) => {
    const normalized = nextId || null;
    setSelectedModelId(normalized);
    saveModelPreference(conversationId ?? threadId, normalized);
  };

  const dispatchPrompt = async (text: string) => {
    setLastFailedPrompt(null);
    await sendPrompt({
      content: text,
      modelId: selectedModelId,
      modelIdentifier: selectedModel?.identifier ?? modelIdentifier ?? null,
      maxTokens,
      useStream: effectiveUseStream,
      useAgent,
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || streamingMessageId) return;
    setInput("");
    await dispatchPrompt(text);
  };

  const isEmpty = messages.length === 0 && !streamingMessageId;

  return (
    <div className="flex h-full flex-col bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 px-4">
        <div className="flex min-w-0 items-center gap-2">
          {!sidebarOpen && onOpenSidebar && (
            <Button
              size="sm"
              variant="ghost"
              onClick={onOpenSidebar}
              title="Open sidebar"
              aria-label="Open sidebar"
            >
              ☰
            </Button>
          )}

          <div className="flex items-center gap-1.5 rounded-xl px-2 py-1 transition hover:bg-slate-100 dark:hover:bg-slate-900">
            <span className="text-sm font-semibold tracking-tight">Nexus AI</span>
            <Select
              aria-label="Select model"
              value={selectedModelId ?? ""}
              disabled={Boolean(streamingMessageId) || loadingModels || models.length === 0}
              onChange={(e) => handleModelChange(e.target.value)}
              className="w-auto max-w-52 cursor-pointer truncate border-transparent bg-transparent px-1.5 py-0.5 text-xs font-medium text-slate-500 shadow-none focus:border-transparent focus:ring-0 dark:bg-transparent dark:text-slate-400"
            >
              {models.length === 0 ? (
                <option value="">{loadingModels ? "Loading..." : "Default"}</option>
              ) : (
                models.map((m) => (
                  <option
                    key={m.id}
                    value={m.id}
                    className="bg-white text-slate-900 dark:bg-slate-900 dark:text-slate-100"
                  >
                    {m.label}
                  </option>
                ))
              )}
            </Select>
          </div>

          <Badge
            tone={effectiveUseStream ? "neutral" : "warning"}
            className="hidden text-[10px] sm:inline-flex"
          >
            {effectiveUseStream ? "SSE" : "Sync"}
          </Badge>
        </div>

        {threadId && (
          <span className="truncate text-xs text-slate-400 tabular-nums dark:text-slate-500">
            {threadId.slice(0, 8)}
          </span>
        )}
      </header>

      <div ref={scrollContainerRef} className="flex-1 overflow-y-auto px-4">
        {isEmpty ? (
          <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center pb-12 text-center">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
              What can I help with?
            </h1>
            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
              {selectedModel ? selectedModel.label : "Ready"} · Per-message TTFT &amp; total timing enabled
            </p>
            <div className="mt-6 grid w-full max-w-xl grid-cols-1 gap-2.5 sm:grid-cols-2">
              {STARTER_PROMPTS.map((item) => (
                <button
                  key={item.title}
                  type="button"
                  onClick={() => void dispatchPrompt(item.prompt)}
                  className="rounded-2xl border border-slate-200/90 bg-slate-50/70 px-4 py-3 text-left transition hover:border-slate-300 hover:bg-slate-100/80 dark:border-slate-800 dark:bg-slate-900/60 dark:hover:border-slate-700 dark:hover:bg-slate-900"
                >
                  <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                    {item.title}
                  </div>
                  <div className="mt-0.5 line-clamp-2 text-xs text-slate-500 dark:text-slate-400">
                    {item.prompt}
                  </div>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-7 py-6">
            {messages.map((msg) => {
              const isStreamingThis = msg.id === streamingMessageId;
              const timing = timingsByMessageId[msg.id] ?? msg.timing ?? null;

              return (
                <MessageBubble
                  key={msg.id}
                  message={{
                    ...msg,
                    isStreaming: isStreamingThis,
                    timing,
                  }}
                />
              );
            })}

            {statusText && !streamingMessageId && (
              <div className="text-xs text-slate-400">{statusText}</div>
            )}

            {error && (
              <div className="flex items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200">
                <span className="min-w-0 truncate">{error}</span>
                {lastFailedPrompt && !streamingMessageId && (
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => void dispatchPrompt(lastFailedPrompt)}
                    className="shrink-0"
                  >
                    Retry
                  </Button>
                )}
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      <Composer
        value={input}
        loading={Boolean(streamingMessageId)}
        disabled={Boolean(streamingMessageId)}
        canStop={Boolean(streamingMessageId)}
        onChange={setInput}
        onSubmit={handleSubmit}
        onStop={stopStreaming}
      />
    </div>
  );
}