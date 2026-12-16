import { ApiError, apiRequest, getAccessToken } from "./client";

const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";

export type ChatRole = "system" | "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  isStreaming?: boolean;
}

export interface PendingInterrupt {
  interrupt_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  reason?: string;
}

export interface AgentTurnRequest {
  thread_id?: string;
  message: string;
  model_id?: string | null;
}

export interface AgentTurnResponse {
  thread_id: string;
  reply: string;
  pending_interrupt: PendingInterrupt | null;
}

export interface AgentResumeRequest {
  thread_id: string;
  interrupt_id: string;
  approved: boolean;
  feedback?: string;
}

export interface StreamCallbacks {
  onThreadId?: (threadId: string) => void;
  onChunk: (delta: string) => void;
  onInterrupt?: (interrupt: PendingInterrupt) => void;
  signal?: AbortSignal;
}

function normalizeAgentResponse(
  raw: Record<string, unknown>,
  fallbackThreadId: string,
): AgentTurnResponse {
  if (typeof raw.error === "string" && raw.error.length > 0) {
    throw new ApiError(raw.error, 502);
  }

  const replyValue = raw.response ?? raw.reply ?? raw.output ?? raw.content ?? "";
  const rawInterrupt = (raw.interrupt_payload ??
    raw.pending_interrupt ??
    raw.interrupt ??
    null) as Record<string, unknown> | null;

  const pendingInterrupt: PendingInterrupt | null = rawInterrupt
    ? {
        interrupt_id: String(rawInterrupt.interrupt_id ?? rawInterrupt.id ?? ""),
        tool_name: String(rawInterrupt.tool_name ?? rawInterrupt.tool ?? "unknown_tool"),
        arguments: (rawInterrupt.arguments ?? rawInterrupt.args ?? {}) as Record<string, unknown>,
        reason: typeof rawInterrupt.reason === "string" ? rawInterrupt.reason : undefined,
      }
    : null;

  return {
    thread_id: String(raw.thread_id ?? fallbackThreadId),
    reply: typeof replyValue === "string" ? replyValue : JSON.stringify(replyValue),
    pending_interrupt: pendingInterrupt,
  };
}

export async function sendAgentTurn(payload: AgentTurnRequest): Promise<AgentTurnResponse> {
  const activeThreadId = payload.thread_id ?? crypto.randomUUID();

  const raw = await apiRequest<Record<string, unknown>>("/api/v1/agent/run", {
    method: "POST",
    body: JSON.stringify({
      thread_id: activeThreadId,
      prompt: payload.message,
      ...(payload.model_id ? { model_id: payload.model_id } : {}),
    }),
  });

  return normalizeAgentResponse(raw, activeThreadId);
}

export async function streamAgentTurn(
  payload: AgentTurnRequest,
  callbacks: StreamCallbacks,
): Promise<string> {
  const activeThreadId = payload.thread_id ?? crypto.randomUUID();
  callbacks.onThreadId?.(activeThreadId);

  const headers = new Headers({
    "Content-Type": "application/json",
    Accept: "text/event-stream",
    "X-Request-ID": crypto.randomUUID(),
  });
  const token = getAccessToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/agent/stream`, {
    method: "POST",
    headers,
    credentials: "include",
    signal: callbacks.signal,
    body: JSON.stringify({
      thread_id: activeThreadId,
      prompt: payload.message,
      ...(payload.model_id ? { model_id: payload.model_id } : {}),
    }),
  });

  if (!response.ok) {
    let detail = `Stream request failed with status ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // Ignore non-JSON body
    }
    throw new ApiError(detail, response.status, response.headers.get("X-Request-ID") ?? undefined);
  }

  if (!response.body) {
    throw new ApiError("ReadableStream not supported by browser response", 500);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      for (const line of frame.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const data = line.slice(5).trimStart();
        if (!data || data === "[DONE]") continue;

        try {
          const parsed = JSON.parse(data) as Record<string, unknown>;
          if (parsed.thread_id && typeof parsed.thread_id === "string") {
            callbacks.onThreadId?.(parsed.thread_id);
          }
          if (parsed.pending_interrupt || parsed.interrupt) {
            callbacks.onInterrupt?.(
              (parsed.pending_interrupt ?? parsed.interrupt) as PendingInterrupt,
            );
          }
          const delta = parsed.delta ?? parsed.content ?? parsed.token ?? parsed.reply;
          if (typeof delta === "string" && delta.length > 0) {
            callbacks.onChunk(delta);
          }
        } catch {
          // Raw text SSE chunk (matches `yield f"data: {chunk}\n\n"`)
          callbacks.onChunk(data);
        }
      }
    }
  }

  return activeThreadId;
}

export async function resumeAgentInterrupt(
  payload: AgentResumeRequest,
): Promise<AgentTurnResponse> {
  const raw = await apiRequest<Record<string, unknown>>("/api/v1/agent/resume", {
    method: "POST",
    body: JSON.stringify({
      thread_id: payload.thread_id,
      interrupt_id: payload.interrupt_id,
      approved: payload.approved,
      ...(payload.feedback ? { feedback: payload.feedback } : {}),
    }),
  });

  return normalizeAgentResponse(raw, payload.thread_id);
}