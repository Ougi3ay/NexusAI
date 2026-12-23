export type ChatRole = "system" | "user" | "assistant" | "tool";

export interface ChatTurn {
  role: ChatRole;
  content: string;
}

export interface StreamTiming {
  first_event_ms?: number | null;
  first_delta_ms?: number | null;
  total_ms?: number | null;
  event_count?: number;
}

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  isStreaming?: boolean;
  timing?: StreamTiming | null;
}

export interface InterruptPayload {
  tool_call_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  reason: string;
}

export interface AgentRunRequest {
  thread_id?: string | null;
  messages: ChatTurn[];
  model_id?: string | null;
  model_identifier?: string | null;
  tool_names?: string[] | null;
  auto_bind_tools?: boolean;
  max_steps?: number;
  temperature?: number;
  max_tokens?: number;
}

export interface AgentRunResponse {
  run_id: string;
  thread_id: string;
  status: "running" | "interrupted" | "completed" | "failed";
  output: string;
  interrupt: InterruptPayload | null;
  error: string | null;
  created_at: string;
  ended_at: string | null;
}

export interface AgentResumeRequest {
  thread_id: string;
  approved: boolean;
  note?: string | null;
}

export interface StreamConversationRequest {
  content: string;
  model_id?: string | null;
  model_identifier?: string | null;
  tool_names?: string[] | null;
  auto_bind_tools?: boolean;
  temperature?: number;
  max_tokens?: number;
  use_agent?: boolean;
}

export interface StreamCallbacks {
  signal?: AbortSignal;
  onChunk: (text: string) => void;
  onThreadId?: (threadId: string) => void;
  onInterrupt?: (interrupt: InterruptPayload) => void;
  onTiming?: (timing: StreamTiming) => void;
}