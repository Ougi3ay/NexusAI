import { apiRequest } from "./client";

export interface DocumentIngestRequest {
  title: string;
  content: string;
  source_uri?: string | null;
  content_type?: string;
  chunk_size?: number;
  chunk_overlap?: number;
  metadata?: Record<string, unknown>;
}

export interface DocumentIngestResponse {
  document_id: string;
  title: string;
  chunks_created: number;
}

export interface SearchResultItem {
  chunk_id: string;
  document_id: string;
  document_title: string;
  chunk_index: number;
  content: string;
  score: number;
}

export interface Citation {
  citation_index: number;
  document_id: string;
  chunk_id: string;
  document_title: string;
  snippet: string;
}

export interface RAGQueryRequest {
  query: string;
  top_k?: number;
  vector_weight?: number;
  model_id?: string | null;
  document_ids?: string[] | null;
}

export interface RAGQueryResponse {
  answer: string;
  citations: Citation[];
  retrieved_chunks: SearchResultItem[];
}

export async function ingestDocument(
  payload: DocumentIngestRequest,
): Promise<DocumentIngestResponse> {
  return apiRequest<DocumentIngestResponse>("/api/v1/rag/ingest", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function queryRagWithCitations(
  payload: RAGQueryRequest,
): Promise<RAGQueryResponse> {
  return apiRequest<RAGQueryResponse>("/api/v1/rag/query", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}