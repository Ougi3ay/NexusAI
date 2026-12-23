import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/libs/api/client";
import {
  createConversation,
  resumeConversation,
  sendConversationMessage,
  streamConversationTurn,
} from "../api/client";
import type { ChatMessage, InterruptPayload } from "../api/types";

export interface SavedThreadSummary {
  id: string;
  title: string;
  updatedAt: string;
}

interface UseChatThreadOptions {
  initialThreadId?: string;
  modelId: string;
  streamEnabled: boolean;
  onThreadSaved?: (summary: SavedThreadSummary) => void;
}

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

export function useChatThread({
  initialThreadId,
  modelId,
  streamEnabled,
  onThreadSaved,
}: UseChatThreadOptions) {
  const [threadId, setThreadId] = useState<string | undefined>(initialThreadId);
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    loadThreadMessages(initialThreadId),
  );
  const [input, setInput] = useState("");
  const [interrupt, setInterrupt] = useState<InterruptPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);

  const activeConversationRef = useRef<string | undefined>(initialThreadId);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (initialThreadId === activeConversationRef.current) return;
    activeConversationRef.current = initialThreadId;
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
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const appendMessage = useCallback(
    (role: ChatMessage["role"], content: string, isStreaming = false) => {
      const id = crypto.randomUUID();
      setMessages((prev) => [...prev, { id, role, content, isStreaming }]);
      return id;
    },
    [],
  );

  const handleStopStreaming = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setMessages((prev) => {
      const cleaned = prev
        .map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
        .filter((m) => m.content.trim().length > 0);
      if (cleaned.length === 1 && cleaned[0].role === "user" && !activeConversationRef.current) {
        setInput(cleaned[0].content);
        return [];
      }
      return cleaned;
    });
    setLoading(false);
  }, []);

  const ensureConversation = useCallback(
    async (titleSeed: string): Promise<string> => {
      if (activeConversationRef.current) {
        return activeConversationRef.current;
      }
      const title = titleSeed.slice(0, 48);
      const created = await createConversation({
        title,
        model_id: modelId || null,
      });
      activeConversationRef.current = created.id;
      setThreadId(created.id);
      onThreadSaved?.({
        id: created.id,
        title,
        updatedAt: new Date().toISOString(),
      });
      return created.id;
    },
    [modelId, onThreadSaved],
  );

  const submitPrompt = useCallback(
    async (promptText: string, skipAppendUser = false) => {
      const trimmed = promptText.trim();
      if (!trimmed || loading) return;

      setError(null);
      setLastFailedPrompt(null);
      setInput("");

      if (!skipAppendUser) {
        appendMessage("user", trimmed);
      }
      setLoading(true);

      let conversationId: string;
      try {
        conversationId = await ensureConversation(trimmed);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to create conversation");
        setLastFailedPrompt(trimmed);
        setLoading(false);
        return;
      }

      if (!streamEnabled) {
        try {
          const res = await sendConversationMessage(conversationId, {
            content: trimmed,
            model_id: modelId || null,
            use_agent: true,
          });
          if (res.output) {
            appendMessage("assistant", res.output);
          }
          setInterrupt(res.interrupt);
          if (res.error) {
            setError(res.error);
          }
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
        await streamConversationTurn(
          conversationId,
          {
            content: trimmed,
            model_id: modelId || null,
            use_agent: true,
          },
          {
            signal: controller.signal,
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
        setError(err instanceof ApiError ? err.message : "Streaming failed");
        setLastFailedPrompt(trimmed);
        setMessages((prev) => prev.filter((m) => m.id !== assistantMsgId));
      } finally {
        abortRef.current = null;
        setLoading(false);
      }
    },
    [appendMessage, ensureConversation, loading, modelId, streamEnabled],
  );

  const handleDecision = useCallback(
    async (approved: boolean, note?: string) => {
      if (!threadId || !interrupt || loading) return;
      setError(null);
      setLoading(true);

      try {
        const res = await resumeConversation(threadId, {
          approved,
          note: note ?? null,
        });
        setInterrupt(res.interrupt);
        if (res.output) {
          appendMessage("assistant", res.output);
        }
        if (res.error) {
          setError(res.error);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to resume conversation");
      } finally {
        setLoading(false);
      }
    },
    [appendMessage, interrupt, loading, threadId],
  );

  return {
    threadId,
    messages,
    input,
    setInput,
    interrupt,
    loading,
    error,
    lastFailedPrompt,
    canStop: loading && Boolean(abortRef.current),
    submitPrompt,
    handleStopStreaming,
    handleDecision,
  };
}