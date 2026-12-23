import { ApiError, apiRequest } from "@/libs/api/client";
import { streamSse, type SseEvent } from "@/libs/api/sse";
import type {
  AgentResumeRequest,
  AgentRunRequest,
  AgentRunResponse,
  InterruptPayload,
  StreamCallbacks,
  StreamConversationRequest,
} from "./types";

export interface ConversationResponse {
  id: string;
  title?: string;
  model_id?: string | null;
  thread_id?: string | null;
}

export interface ConversationResumeRequest {
  approved: boolean;
  note?: string | null;
}

function parseInterrupt(raw: unknown): InterruptPayload | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  const toolName = obj.tool_name ?? obj.tool;
  if (typeof toolName !== "string" && typeof obj.tool_call_id !== "string") {
    return null;
  }
  return {
    tool_call_id: String(obj.tool_call_id ?? obj.interrupt_id ?? obj.id ?? ""),
    tool_name: String(toolName ?? "unknown_tool"),
    arguments: (obj.arguments ?? obj.args ?? {}) as Record<string, unknown>,
    reason: typeof obj.reason === "string" ? obj.reason : "",
  };
}

export async function createConversation(payload: {
  title: string;
  model_id?: string | null;
}): Promise<ConversationResponse> {
  return apiRequest<ConversationResponse>("/api/v1/chat/conversations", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function sendConversationMessage(
  conversationId: string,
  payload: StreamConversationRequest,
): Promise<AgentRunResponse> {
  return apiRequest<AgentRunResponse>(
    `/api/v1/chat/conversations/${conversationId}/messages`,
    {
      method: "POST",
      body: JSON.stringify({
        auto_bind_tools: true,
        temperature: 0.3,
        max_tokens: 2048,
        use_agent: true,
        ...payload,
      }),
    },
  );
}

export async function resumeConversation(
  conversationId: string,
  payload: ConversationResumeRequest,
): Promise<AgentRunResponse> {
  return apiRequest<AgentRunResponse>(
    `/api/v1/chat/conversations/${conversationId}/resume`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export async function runAgent(payload: AgentRunRequest): Promise<AgentRunResponse> {
  return apiRequest<AgentRunResponse>("/api/v1/agent/run", {
    method: "POST",
    body: JSON.stringify({
      auto_bind_tools: true,
      max_steps: 8,
      temperature: 0.3,
      max_tokens: 2048,
      ...payload,
    }),
  });
}

export async function resumeAgent(payload: AgentResumeRequest): Promise<AgentRunResponse> {
  return apiRequest<AgentRunResponse>("/api/v1/agent/resume", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function streamConversationTurn(
  conversationId: string,
  payload: StreamConversationRequest,
  callbacks: StreamCallbacks,
): Promise<void> {
  const handleEvent = (evt: SseEvent) => {
    let parsed: Record<string, unknown> | null = null;
    try {
      parsed = JSON.parse(evt.data) as Record<string, unknown>;
    } catch {
      if (evt.event === "error") {
        throw new ApiError(evt.data || "SSE error event", 502, evt.id);
      }
      if (evt.event === "delta" || evt.event === "message") {
        callbacks.onChunk(evt.data);
      }
      return;
    }

    if (typeof parsed.thread_id === "string") {
      callbacks.onThreadId?.(parsed.thread_id);
    }

    const rawError =
      typeof parsed.error === "string"
        ? parsed.error
        : typeof parsed.detail === "string"
          ? parsed.detail
          : typeof parsed.message === "string" && evt.event === "error"
            ? parsed.message
            : null;

    if (evt.event === "error" || (rawError && rawError.length > 0)) {
      throw new ApiError(rawError || evt.data || "Stream error", 502, evt.id, parsed);
    }

    const interrupt = parseInterrupt(
      parsed.interrupt ?? parsed.interrupt_payload ?? parsed.pending_interrupt,
    );
    if (interrupt) {
      callbacks.onInterrupt?.(interrupt);
    }

    if (evt.event === "delta" || evt.event === "message") {
      const delta =
        parsed.text ?? parsed.delta ?? parsed.content ?? parsed.token ?? parsed.output;
      if (typeof delta === "string" && delta.length > 0) {
        callbacks.onChunk(delta);
      }
    }
  };

  await streamSse(`/api/v1/chat/conversations/${conversationId}/stream`, {
    method: "POST",
    signal: callbacks.signal,
    body: {
      auto_bind_tools: true,
      temperature: 0.3,
      max_tokens: 2048,
      use_agent: true,
      ...payload,
    },
    onEvent: handleEvent,
  });
}