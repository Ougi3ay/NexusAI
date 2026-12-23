import { apiRequest } from "@/libs/api/client";
import type {
  ModelRegisterRequest,
  ModelResponse,
  ProviderCreateRequest,
  ProviderResponse,
} from "./types";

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