export type ProviderType =
  | "openai"
  | "openrouter"
  | "anthropic"
  | "gemini"
  | "ollama"
  | "huggingface";

export interface ProviderCreateRequest {
  name: ProviderType;
  base_url?: string | null;
  api_key?: string | null;
}

export interface ProviderResponse {
  id: string;
  name: ProviderType;
  base_url: string | null;
  is_active: boolean;
  is_healthy: boolean;
}

export interface ModelCapabilities {
  streaming?: boolean;
  tool_calling?: boolean;
  vision?: boolean;
  json_mode?: boolean;
  max_context_tokens?: number;
}

export interface ModelRegisterRequest {
  provider_id: string;
  model_identifier: string;
  display_name: string;
  capabilities?: ModelCapabilities;
  input_cost_per_1k?: string | number;
  output_cost_per_1k?: string | number;
  fallback_model_id?: string | null;
}

export interface ModelResponse {
  id: string;
  provider_id: string;
  model_identifier: string;
  display_name: string;
  capabilities: Record<string, unknown>;
  input_cost_per_1k: string;
  output_cost_per_1k: string;
  fallback_model_id: string | null;
  is_active: boolean;
}