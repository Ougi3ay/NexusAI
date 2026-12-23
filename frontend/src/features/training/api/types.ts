export type TrainingMethod = "sft" | "dpo" | "eval";
export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface DatasetSample {
  prompt: string;
  completion: string;
  metadata?: Record<string, unknown>;
}

export interface CreateDatasetRequest {
  name: string;
  format?: "jsonl";
  samples: DatasetSample[];
  storage_uri?: string | null;
  metadata?: Record<string, unknown>;
}

export interface DatasetResponse {
  id: string;
  name: string;
  format: string;
  row_count: number;
  checksum_sha256: string;
  storage_uri: string | null;
  created_at: string;
}

export interface StartTrainingJobRequest {
  dataset_id: string;
  base_model: string;
  method?: TrainingMethod;
  hyperparameters?: Record<string, unknown>;
}

export interface TrainingJobResponse {
  id: string;
  dataset_id: string;
  base_model: string;
  method: TrainingMethod | string;
  status: JobStatus;
  hyperparameters: Record<string, unknown>;
  metrics: Record<string, unknown>;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  ended_at: string | null;
}

export interface EvalCaseInput {
  case_id: string;
  prompt: string;
  answer: string;
  expected_keywords?: string[];
  context_snippets?: string[];
  require_citations?: boolean;
  max_tokens_allowed?: number;
  tokens_used?: number;
}

export interface EvalCaseResult {
  case_id: string;
  passed: boolean;
  keyword_coverage: number;
  citation_present: boolean;
  within_token_budget: boolean;
  reasons: string[];
}

export interface EvalRunRequest {
  suite_name: string;
  cases: EvalCaseInput[];
}

export interface EvalRunResponse {
  suite_name: string;
  total_cases: number;
  passed_cases: number;
  pass_rate: number;
  results: EvalCaseResult[];
}