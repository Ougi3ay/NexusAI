import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "@/libs/api/client";
import {
  createConversation,
  sendConversationMessage,
  streamConversationTurn,
} from "../api/client";
import type { StreamTiming } from "../api/types";
import {
  loadTimingMap,
  saveMessageTiming,
  type TimingMap,
} from "../timingStorage";

export interface ThreadMessage {
  id: string;
  role: "system" | "user" | "assistant" | "tool";
  content: string;
  timing?: StreamTiming | null;
}

export interface SavedThreadSummary {
  id: string;
  title?: string;
  thread_id?: string | null;
  model_id?: string | null;
}

interface ConversationDetailPayload {
  id: string;
  title?: string;
  thread_id?: string | null;
  model_id?: string | null;
  messages: Array<{
    id: string;
    role: "system" | "user" | "assistant" | "tool";
    content: string;
  }>;
}

const LATEST_TIMING_PREFIX = "nexusai.latest_timing.";

function readLatestTiming(conversationId: string): StreamTiming | null {
  try {
    const raw = window.sessionStorage.getItem(`${LATEST_TIMING_PREFIX}${conversationId}`);
    if (!raw) return null;
    return JSON.parse(raw) as StreamTiming;
  } catch {
    return null;
  }
}

function writeLatestTiming(conversationId: string, timing: StreamTiming): void {
  try {
    window.sessionStorage.setItem(
      `${LATEST_TIMING_PREFIX}${conversationId}`,
      JSON.stringify(timing),
    );
  } catch {
    // Ignore storage errors.
  }
}

function clearLatestTiming(conversationId: string): void {
  try {
    window.sessionStorage.removeItem(`${LATEST_TIMING_PREFIX}${conversationId}`);
  } catch {
    // Ignore storage errors.
  }
}

export function useChatThread(initialConversationId?: string | null) {
  const [conversationId, setConversationId] = useState<string | null>(
    initialConversationId ?? null,
  );
  const [threadId, setThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ThreadMessage[]>([]);
  const [timingsByMessageId, setTimingsByMessageId] = useState<TimingMap>(() =>
    loadTimingMap(),
  );
  const [streamingMessageId, setStreamingMessageId] = useState<string | null>(null);
  const [statusText, setStatusText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const hydrateConversation = useCallback(async (convId: string) => {
    const detail = await apiRequest<ConversationDetailPayload>(
      `/api/v1/chat/conversations/${convId}`,
    );
    setConversationId(detail.id);
    setThreadId(detail.thread_id ?? null);

    let map = loadTimingMap();
    const pendingLatest = readLatestTiming(detail.id);
    if (pendingLatest && detail.messages.length > 0) {
      const lastAssistant = [...detail.messages]
        .reverse()
        .find((m) => m.role === "assistant");
      if (lastAssistant && !map[lastAssistant.id]) {
        map = saveMessageTiming(lastAssistant.id, pendingLatest);
      }
      clearLatestTiming(detail.id);
    }

    setTimingsByMessageId(map);
    setMessages(
      detail.messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        timing: map[m.id] ?? null,
      })),
    );
  }, []);

  useEffect(() => {
    if (!initialConversationId) return;
    void hydrateConversation(initialConversationId);
  }, [hydrateConversation, initialConversationId]);

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStreamingMessageId(null);
    setStatusText(null);
  }, []);

  const sendPrompt = useCallback(
    async (opts: {
      content: string;
      modelId?: string | null;
      modelIdentifier?: string | null;
      maxTokens?: number;
      useStream?: boolean;
      useAgent?: boolean;
    }) => {
      const trimmed = opts.content.trim();
      if (!trimmed) return;

      setError(null);
      let activeConvId = conversationId;
      if (!activeConvId) {
        const created = await createConversation({
          title: trimmed.slice(0, 60) || "New Chat",
          model_id: opts.modelId ?? null,
        });
        activeConvId = created.id;
        setConversationId(created.id);
        setThreadId(created.thread_id ?? null);
      }

      const tempUserId = `temp-user-${crypto.randomUUID()}`;
      const tempAssistantId = `temp-assistant-${crypto.randomUUID()}`;
      const turnStartedAt = performance.now();
      let firstChunkAt: number | null = null;
      let capturedTiming: StreamTiming | null = null;

      setMessages((prev) => [
        ...prev,
        { id: tempUserId, role: "user", content: trimmed },
        { id: tempAssistantId, role: "assistant", content: "", timing: null },
      ]);

      const useStream = opts.useStream ?? true;

      if (!useStream) {
        setStreamingMessageId(tempAssistantId);
        setStatusText("Thinking...");
        try {
          const res = await sendConversationMessage(activeConvId, {
            content: trimmed,
            model_id: opts.modelId ?? null,
            model_identifier: opts.modelIdentifier ?? null,
            max_tokens: opts.maxTokens ?? 8192,
            use_agent: opts.useAgent ?? true,
          });
          const totalMs = Math.round((performance.now() - turnStartedAt) * 10) / 10;
          const timing: StreamTiming = { total_ms: totalMs };
          writeLatestTiming(activeConvId, timing);
          const nextMap = saveMessageTiming(tempAssistantId, timing);
          setTimingsByMessageId(nextMap);

          setMessages((prev) =>
            prev.map((m) =>
              m.id === tempAssistantId
                ? {
                    ...m,
                    content: res.output ?? "",
                    timing,
                  }
                : m,
            ),
          );
          await hydrateConversation(activeConvId);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Failed to send message");
          setMessages((prev) => prev.filter((m) => m.id !== tempAssistantId));
        } finally {
          setStreamingMessageId(null);
          setStatusText(null);
        }
        return;
      }

      const controller = new AbortController();
      abortRef.current = controller;
      setStreamingMessageId(tempAssistantId);
      setStatusText("Thinking...");

      try {
        await streamConversationTurn(
          activeConvId,
          {
            content: trimmed,
            model_id: opts.modelId ?? null,
            model_identifier: opts.modelIdentifier ?? null,
            max_tokens: opts.maxTokens ?? 8192,
            use_agent: opts.useAgent ?? true,
          },
          {
            signal: controller.signal,
            onThreadId: (tid) => setThreadId(tid),
            onChunk: (chunk) => {
              if (firstChunkAt === null) {
                firstChunkAt = performance.now();
              }
              setStatusText(null);
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === tempAssistantId ? { ...m, content: m.content + chunk } : m,
                ),
              );
            },
            onTiming: (timing) => {
              const clientTotalMs =
                Math.round((performance.now() - turnStartedAt) * 10) / 10;
              const clientTtftMs =
                firstChunkAt !== null
                  ? Math.round((firstChunkAt - turnStartedAt) * 10) / 10
                  : null;
              capturedTiming = {
                first_event_ms: timing.first_event_ms ?? clientTtftMs,
                first_delta_ms: timing.first_delta_ms ?? clientTtftMs,
                total_ms: timing.total_ms ?? clientTotalMs,
                event_count: timing.event_count,
              };
              writeLatestTiming(activeConvId!, capturedTiming);
              const nextMap = saveMessageTiming(tempAssistantId, capturedTiming);
              setTimingsByMessageId(nextMap);
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === tempAssistantId ? { ...m, timing: capturedTiming } : m,
                ),
              );
            },
          },
        );

        await hydrateConversation(activeConvId);
      } catch (err) {
        if ((err as { name?: string })?.name !== "AbortError") {
          setError(err instanceof Error ? err.message : "Stream failed");
        }
        setMessages((prev) =>
          prev.filter((m) => !(m.id === tempAssistantId && m.content.trim().length === 0)),
        );
      } finally {
        abortRef.current = null;
        setStreamingMessageId(null);
        setStatusText(null);
      }
    },
    [conversationId, hydrateConversation],
  );

  return {
    conversationId,
    threadId,
    messages,
    timingsByMessageId,
    streamingMessageId,
    statusText,
    error,
    sendPrompt,
    stopStreaming,
    hydrateConversation,
  };
}