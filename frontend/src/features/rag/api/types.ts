export type RagSearchMode = "hybrid" | "vector" | "keyword";

export interface DocumentResponse {
  id: string;
  title: string;
  source_uri: string | null;
  status: string;
  chunk_count: number;
  created_at: string;
}

export interface IngestDocumentRequest {
  title: string;
  content: string;
  source_uri?: string | null;
  metadata?: Record<string, unknown>;
  chunk_size?: number;
  chunk_overlap?: number;
}

export interface Citation {
  citation_index: number;
  document_id: string;
  chunk_id: string;
  title: string;
  source_uri: string | null;
  chunk_index: number;
  score: number;
  excerpt: string;
}

export interface RagQueryRequest {
  query: string;
  top_k?: number;
  mode?: RagSearchMode;
  vector_weight?: number;
  document_ids?: string[] | null;
  run_id?: string | null;
}

export interface RagQueryResponse {
  query: string;
  mode: string;
  citations: Citation[];
  context_text: string;
}