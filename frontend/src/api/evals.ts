import { apiRequest } from "./client";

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

export async function runEvalSuite(payload: EvalRunRequest): Promise<EvalRunResponse> {
  return apiRequest<EvalRunResponse>("/api/v1/evals/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}