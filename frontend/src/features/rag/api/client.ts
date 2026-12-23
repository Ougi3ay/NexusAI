import { apiRequest } from "@/libs/api/client";
import type {
  DocumentResponse,
  IngestDocumentRequest,
  RagQueryRequest,
  RagQueryResponse,
} from "./types";

export async function listDocuments(): Promise<DocumentResponse[]> {
  return apiRequest<DocumentResponse[]>("/api/v1/rag/documents", {
    method: "GET",
  });
}

export async function ingestDocument(
  payload: IngestDocumentRequest,
): Promise<DocumentResponse> {
  return apiRequest<DocumentResponse>("/api/v1/rag/documents", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deleteDocument(documentId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/rag/documents/${documentId}`, {
    method: "DELETE",
  });
}

export async function queryRagWithCitations(
  payload: RagQueryRequest,
): Promise<RagQueryResponse> {
  return apiRequest<RagQueryResponse>("/api/v1/rag/query", {
    method: "POST",
    body: JSON.stringify({
      mode: "hybrid",
      vector_weight: 0.7,
      top_k: 5,
      ...payload,
    }),
  });
}