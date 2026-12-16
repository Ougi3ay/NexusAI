import { apiRequest } from "./client";

export type ProviderType = "openai" | "anthropic" | "gemini" | "ollama" | "vllm" | string;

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

export async function listProviders(): Promise<ProviderResponse[]> {
  return apiRequest<ProviderResponse[]>("/api/v1/models/providers", {
    method: "GET",
  });
}

export async function listModels(): Promise<ModelResponse[]> {
  return apiRequest<ModelResponse[]>("/api/v1/models", {
    method: "GET",
  });
}

export async function createProvider(
  payload: ProviderCreateRequest,
): Promise<ProviderResponse> {
  return apiRequest<ProviderResponse>("/api/v1/models/providers", {
    method: "POST",
    body: JSON.stringify({
      name: payload.name,
      ...(payload.base_url ? { base_url: payload.base_url } : {}),
      ...(payload.api_key ? { api_key: payload.api_key } : {}),
    }),
  });
}

export async function checkProviderHealth(providerId: string): Promise<ProviderResponse> {
  return apiRequest<ProviderResponse>(`/api/v1/models/providers/${providerId}/health`, {
    method: "POST",
  });
}

export async function registerModel(payload: ModelRegisterRequest): Promise<ModelResponse> {
  return apiRequest<ModelResponse>("/api/v1/models", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}