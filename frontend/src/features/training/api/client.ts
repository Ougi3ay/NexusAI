import { apiRequest } from "@/libs/api/client";
import type {
  CreateDatasetRequest,
  DatasetResponse,
  EvalRunRequest,
  EvalRunResponse,
  StartTrainingJobRequest,
  TrainingJobResponse,
} from "./types";

export async function listDatasets(): Promise<DatasetResponse[]> {
  return apiRequest<DatasetResponse[]>("/api/v1/training/datasets", {
    method: "GET",
  });
}

export async function registerDataset(
  payload: CreateDatasetRequest,
): Promise<DatasetResponse> {
  return apiRequest<DatasetResponse>("/api/v1/training/datasets", {
    method: "POST",
    body: JSON.stringify({
      format: "jsonl",
      ...payload,
    }),
  });
}

export async function listTrainingJobs(limit = 50): Promise<TrainingJobResponse[]> {
  return apiRequest<TrainingJobResponse[]>(`/api/v1/training/jobs?limit=${limit}`, {
    method: "GET",
  });
}

export async function submitTrainingJob(
  payload: StartTrainingJobRequest,
): Promise<TrainingJobResponse> {
  return apiRequest<TrainingJobResponse>("/api/v1/training/jobs", {
    method: "POST",
    body: JSON.stringify({
      method: "sft",
      ...payload,
    }),
  });
}

export async function getTrainingJob(jobId: string): Promise<TrainingJobResponse> {
  return apiRequest<TrainingJobResponse>(`/api/v1/training/jobs/${jobId}`, {
    method: "GET",
  });
}

export async function cancelTrainingJob(jobId: string): Promise<TrainingJobResponse> {
  return apiRequest<TrainingJobResponse>(`/api/v1/training/jobs/${jobId}/cancel`, {
    method: "POST",
  });
}

export async function runEvalSuite(payload: EvalRunRequest): Promise<EvalRunResponse> {
  return apiRequest<EvalRunResponse>("/api/v1/evals/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}