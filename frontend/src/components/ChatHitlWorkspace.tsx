import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  resumeAgentInterrupt,
  sendAgentTurn,
  streamAgentTurn,
  type ChatMessage,
  type PendingInterrupt,
} from "../api/chat";
import { ApiError } from "../api/client";
import { listModels, type ModelResponse } from "../api/models";
import Prism from "prismjs";
import "prismjs/themes/prism-okaidia.css";
import "prismjs/components/prism-clike";
import "prismjs/components/prism-javascript";
import "prismjs/components/prism-typescript";
import "prismjs/components/prism-jsx";
import "prismjs/components/prism-tsx";
import "prismjs/components/prism-python";
import "prismjs/components/prism-bash";
import "prismjs/components/prism-json";
import "prismjs/components/prism-sql";

export interface SavedThreadSummary {
  id: string;
  title: string;
  updatedAt: string;
}

interface ChatHitlWorkspaceProps {
  sidebarOpen?: boolean;
  onOpenSidebar?: () => void;
  initialThreadId?: string;
  onThreadSaved?: (summary: SavedThreadSummary) => void;
}

const STARTER_PROMPTS = [
  "Summarize the architecture of Nexus AI in 3 bullet points",
  "Write a Python async FastAPI health check endpoint",
  "Explain how LangGraph Human-in-the-Loop checkpoints work",
  "Help me debug a SQLAlchemy async session issue",
];

function threadMessagesKey(threadId: string) {
  return `nexus_thread_msgs_${threadId}`;
}

function loadThreadMessages(id?: string): ChatMessage[] {
  if (!id) return [];
  try {
    const raw = localStorage.getItem(threadMessagesKey(id));
    return raw ? (JSON.parse(raw) as ChatMessage[]) : [];
  } catch {
    return [];
  }
}

function CodeBlock({
  className,
  children,
}: {
  className?: string;
  children?: React.ReactNode;
}) {
  const [copied, setCopied] = useState(false);
  const match = /language-(\w+)/.exec(className || "");
  const codeText = String(children ?? "").replace(/\n$/, "");

  if (!match) {
    return (
      <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[13px] text-slate-800">
        {children}
      </code>
    );
  }

  const lang = match[1].toLowerCase();
  const grammar = Prism.languages[lang];
  const highlightedHtml = grammar ? Prism.highlight(codeText, grammar, lang) : null;

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-slate-800 bg-[#272822] text-slate-100">
      <div className="flex items-center justify-between border-b border-slate-700/80 bg-slate-900 px-3.5 py-1.5 text-xs text-slate-400">
        <span className="font-mono">{lang}</span>
        <button
          type="button"
          onClick={async () => {
            await navigator.clipboard.writeText(codeText);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}
          className="rounded px-2 py-0.5 text-slate-300 transition hover:bg-slate-800 hover:text-white"
        >
          {copied ? "Copied!" : "Copy code"}
        </button>
      </div>
      <pre className="m-0 overflow-x-auto bg-transparent p-3.5 text-[13px] leading-6">
        {highlightedHtml ? (
          <code
            className={`language-${lang}`}
            dangerouslySetInnerHTML={{ __html: highlightedHtml }}
          />
        ) : (
          <code className={`language-${lang}`}>{codeText}</code>
        )}
      </pre>
    </div>
  );
}

export function ChatHitlWorkspace({
  sidebarOpen = true,
  onOpenSidebar,
  initialThreadId,
  onThreadSaved,
}: ChatHitlWorkspaceProps) {
  const [threadId, setThreadId] = useState<string | undefined>(initialThreadId);
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    loadThreadMessages(initialThreadId),
  );
  const [input, setInput] = useState("");
  const [interrupt, setInterrupt] = useState<PendingInterrupt | null>(null);
  const [loading, setLoading] = useState(false);
  const [streamEnabled, setStreamEnabled] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const [models, setModels] = useState<ModelResponse[]>([]);
  const [selectedModelId, setSelectedModelId] = useState<string>("");
  const [loadingModels, setLoadingModels] = useState<boolean>(true);

  const activeThreadRef = useRef<string | undefined>(initialThreadId);
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    if (initialThreadId === activeThreadRef.current) return;
    activeThreadRef.current = initialThreadId;
    setThreadId(initialThreadId);
    setInterrupt(null);
    setError(null);
    setLastFailedPrompt(null);
    setMessages(loadThreadMessages(initialThreadId));
  }, [initialThreadId]);

  useEffect(() => {
    if (!threadId || messages.length === 0) return;
    const clean = messages
      .filter((m) => m.content.trim().length > 0)
      .map(({ isStreaming: _ignored, ...rest }) => rest);
    if (clean.length > 0) {
      localStorage.setItem(threadMessagesKey(threadId), JSON.stringify(clean));
    }
  }, [threadId, messages]);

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
        setError(err instanceof ApiError ? err.message : "Failed to load registered models");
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
  }, [messages, interrupt, error]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [input]);

  const appendMessage = (role: ChatMessage["role"], content: string, isStreaming = false) => {
    const id = crypto.randomUUID();
    setMessages((prev) => [...prev, { id, role, content, isStreaming }]);
    return id;
  };

  const handleStopStreaming = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setMessages((prev) => {
      const cleaned = prev
        .map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
        .filter((m) => m.content.trim().length > 0);
      // If stopped before any assistant text arrived on turn 1, restore empty starter cards
      if (cleaned.length === 1 && cleaned[0].role === "user" && !activeThreadRef.current) {
        setInput(cleaned[0].content);
        return [];
      }
      return cleaned;
    });
    setLoading(false);
  };

  const submitPrompt = async (promptText: string, skipAppendUser = false) => {
    const trimmed = promptText.trim();
    if (!trimmed || loading) return;

    setError(null);
    setLastFailedPrompt(null);
    setInput("");
    if (!skipAppendUser) {
      appendMessage("user", trimmed);
    }
    setLoading(true);

    const recordThread = (id: string) => {
      const isFirstTurn = !activeThreadRef.current;
      activeThreadRef.current = id;
      setThreadId(id);
      if (isFirstTurn) {
        onThreadSaved?.({
          id,
          title: trimmed.slice(0, 48),
          updatedAt: new Date().toISOString(),
        });
      }
    };

    if (!streamEnabled) {
      try {
        const res = await sendAgentTurn({
          thread_id: activeThreadRef.current,
          message: trimmed,
          model_id: selectedModelId || null,
        });
        recordThread(res.thread_id);
        if (res.reply) {
          appendMessage("assistant", res.reply);
        }
        setInterrupt(res.pending_interrupt);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to send message");
        setLastFailedPrompt(trimmed);
      } finally {
        setLoading(false);
      }
      return;
    }

    const assistantMsgId = appendMessage("assistant", "", true);
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamAgentTurn(
        {
          thread_id: activeThreadRef.current,
          message: trimmed,
          model_id: selectedModelId || null,
        },
        {
          signal: controller.signal,
          onThreadId: (id) => recordThread(id),
          onChunk: (delta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, content: m.content + delta } : m,
              ),
            );
          },
          onInterrupt: (pending) => setInterrupt(pending),
        },
      );
      setMessages((prev) =>
        prev
          .map((m) => (m.id === assistantMsgId ? { ...m, isStreaming: false } : m))
          .filter((m) => !(m.id === assistantMsgId && m.content.length === 0)),
      );
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (err instanceof ApiError && (err.status === 404 || err.status === 405)) {
        try {
          const res = await sendAgentTurn({
            thread_id: activeThreadRef.current,
            message: trimmed,
            model_id: selectedModelId || null,
          });
          recordThread(res.thread_id);
          setMessages((prev) =>
            prev
              .map((m) =>
                m.id === assistantMsgId
                  ? { ...m, content: res.reply, isStreaming: false }
                  : m,
              )
              .filter((m) => !(m.id === assistantMsgId && m.content.length === 0)),
          );
          setInterrupt(res.pending_interrupt);
          return;
        } catch (fallbackErr) {
          setError(
            fallbackErr instanceof ApiError ? fallbackErr.message : "Failed to send message",
          );
          setLastFailedPrompt(trimmed);
        }
      } else {
        setError(err instanceof ApiError ? err.message : "Streaming failed");
        setLastFailedPrompt(trimmed);
      }
      setMessages((prev) => prev.filter((m) => m.id !== assistantMsgId));
    } finally {
      abortRef.current = null;
      setLoading(false);
    }
  };

  const handleSend = (e: FormEvent) => {
    e.preventDefault();
    void submitPrompt(input);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitPrompt(input);
    }
  };

  const handleDecision = async (approved: boolean) => {
    if (!threadId || !interrupt || loading) return;
    setError(null);
    setLoading(true);

    try {
      const res = await resumeAgentInterrupt({
        thread_id: threadId,
        interrupt_id: interrupt.interrupt_id,
        approved,
      });
      setInterrupt(res.pending_interrupt);
      if (res.reply) {
        appendMessage("assistant", res.reply);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to resume agent");
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1500);
  };

  return (
    <div className="flex h-full flex-col bg-white">
      {/* Minimal Top Bar */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-100 px-4">
        <div className="flex items-center gap-2">
          {!sidebarOpen && onOpenSidebar && (
            <button
              type="button"
              onClick={onOpenSidebar}
              title="Open sidebar"
              className="rounded-lg p-2 text-slate-500 transition hover:bg-slate-100"
            >
              ☰
            </button>
          )}

          <select
            aria-label="Select Model"
            value={selectedModelId}
            disabled={loadingModels || models.length === 0 || Boolean(threadId)}
            onChange={(e) => setSelectedModelId(e.target.value)}
            className="cursor-pointer rounded-xl px-3 py-1.5 text-sm font-semibold text-slate-800 transition hover:bg-slate-100 focus:outline-none disabled:cursor-default disabled:opacity-75"
          >
            {loadingModels ? (
              <option value="">Loading models...</option>
            ) : models.length === 0 ? (
              <option value="">No registered models</option>
            ) : (
              models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.display_name}
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex items-center gap-3 text-xs text-slate-400">
          {threadId && <span className="hidden sm:inline">Thread {threadId.slice(0, 8)}</span>}
          <label className="flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1 text-slate-600 transition hover:bg-slate-50">
            <input
              type="checkbox"
              checked={streamEnabled}
              onChange={(e) => setStreamEnabled(e.target.checked)}
              disabled={loading}
            />
            <span>SSE</span>
          </label>
        </div>
      </header>

      {/* Scrollable Centered Conversation Column */}
      <div className="flex-1 overflow-y-auto px-4">
        <div className="mx-auto flex max-w-3xl flex-col gap-6 py-6">
          {messages.length === 0 ? (
            <div className="animate-msg-enter flex min-h-[55vh] flex-col items-center justify-center text-center">
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-slate-900 text-base font-bold text-white shadow-xs">
                N
              </div>
              <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
                What can I help with?
              </h2>
              <p className="mt-1 text-sm text-slate-500">
                Powered by Nexus AI Orchestrator &amp; OpenRouter
              </p>

              <div className="mt-8 grid w-full max-w-2xl gap-2.5 sm:grid-cols-2">
                {STARTER_PROMPTS.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    disabled={loading}
                    onClick={() => void submitPrompt(suggestion)}
                    className="rounded-2xl border border-slate-200 p-3.5 text-left text-xs leading-relaxed text-slate-700 transition duration-150 hover:-translate-y-0.5 hover:border-slate-300 hover:bg-slate-50 hover:shadow-2xs disabled:opacity-50"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) =>
              m.role === "user" ? (
                <div key={m.id} className="animate-msg-enter flex justify-end">
                  <div className="max-w-[75%] rounded-3xl bg-slate-100 px-5 py-3 text-[15px] leading-relaxed whitespace-pre-wrap text-slate-900">
                    {m.content}
                  </div>
                </div>
              ) : (
                <div key={m.id} className="animate-msg-enter group flex items-start gap-3.5">
                  <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-slate-200 bg-white text-xs font-bold text-slate-800">
                    N
                  </div>
                  <div className="min-w-0 flex-1 text-[15px] leading-7 text-slate-800">
                    {m.isStreaming && !m.content ? (
                      <div className="flex items-center gap-2 py-1 text-sm text-slate-400">
                        <span className="inline-block h-2 w-2 animate-ping rounded-full bg-slate-400" />
                        <span>Thinking...</span>
                      </div>
                    ) : (
                      <div className="space-y-3 text-[15px] leading-7 text-slate-800 [&_li]:ml-5 [&_li]:list-disc [&_ol>li]:list-decimal [&_p]:leading-7">
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{ code: CodeBlock }}
                        >
                          {m.content}
                        </ReactMarkdown>
                      </div>
                    )}
                    {m.isStreaming && m.content && (
                      <span className="ml-1 inline-block h-4 w-2 animate-pulse rounded-xs bg-slate-400 align-middle" />
                    )}
                    {!m.isStreaming && m.content && (
                      <div className="mt-1.5 opacity-0 transition duration-150 group-hover:opacity-100">
                        <button
                          type="button"
                          onClick={() => void handleCopy(m.id, m.content)}
                          className="rounded-md px-2 py-0.5 text-xs text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                        >
                          {copiedId === m.id ? "Copied" : "Copy"}
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ),
            )
          )}

          {error && (
            <div className="animate-msg-enter flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              <span>{error}</span>
              {lastFailedPrompt && (
                <button
                  type="button"
                  onClick={() => void submitPrompt(lastFailedPrompt, true)}
                  className="shrink-0 rounded-lg border border-red-300 bg-white px-3 py-1 text-xs font-medium text-red-700 hover:bg-red-100"
                >
                  Retry
                </button>
              )}
            </div>
          )}

          {interrupt && (
            <div className="animate-msg-enter rounded-2xl border border-amber-300 bg-amber-50 p-4">
              <div className="text-sm font-semibold text-amber-950">
                Approval Required: <code>{interrupt.tool_name}</code>
              </div>
              {interrupt.reason && (
                <p className="mt-1 text-xs text-amber-900">{interrupt.reason}</p>
              )}
              <pre className="mt-2 overflow-x-auto rounded-xl bg-amber-100/80 p-3 text-xs text-amber-950">
                {JSON.stringify(interrupt.arguments, null, 2)}
              </pre>
              <div className="mt-3 flex gap-2">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => void handleDecision(true)}
                  className="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  Approve &amp; Resume
                </button>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => void handleDecision(false)}
                  className="rounded-xl bg-red-600 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
                >
                  Reject
                </button>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      {/* Bottom Floating Pill Composer */}
      <div className="shrink-0 bg-white px-4 pt-2 pb-4">
        <form
          onSubmit={handleSend}
          className="mx-auto flex max-w-3xl items-end gap-2 rounded-3xl border border-slate-300 bg-slate-50 px-4 py-2.5 shadow-xs transition duration-150 focus-within:border-slate-400 focus-within:bg-white focus-within:shadow-sm"
        >
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message Nexus AI..."
            disabled={loading || Boolean(interrupt)}
            className="max-h-44 flex-1 resize-none bg-transparent py-1 text-[15px] text-slate-900 placeholder-slate-400 focus:outline-none disabled:opacity-60"
          />

          {loading && abortRef.current ? (
            <button
              type="button"
              onClick={handleStopStreaming}
              title="Stop generating"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs text-white transition hover:bg-slate-700"
            >
              ■
            </button>
          ) : (
            <button
              type="submit"
              disabled={loading || Boolean(interrupt) || !input.trim()}
              title="Send message"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:bg-slate-300"
            >
              ↑
            </button>
          )}
        </form>
        <p className="mt-2 text-center text-[11px] text-slate-400">
          Enter to send • Shift+Enter for new line • Checkpointed via LangGraph
        </p>
      </div>
    </div>
  );
}