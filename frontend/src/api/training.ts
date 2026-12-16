import { apiRequest } from "./client";

export type FineTuneMethod = "lora" | "qlora" | "full";
export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface Hyperparameters {
  epochs?: number;
  batch_size?: number;
  learning_rate?: number;
  lora_r?: number;
  lora_alpha?: number;
  lora_dropout?: number;
  max_seq_length?: number;
}

export interface DatasetRegisterRequest {
  name: string;
  storage_uri: string;
  samples: Array<Record<string, string>>;
}

export interface DatasetResponse {
  id: string;
  name: string;
  format: string;
  storage_uri: string;
  sample_count: number;
  is_validated: boolean;
  validation_summary: Record<string, unknown>;
  created_at: string;
}

export interface TrainingJobCreate {
  dataset_id: string;
  base_model: string;
  method: FineTuneMethod;
  hyperparameters?: Hyperparameters;
}

export interface TrainingJobResponse {
  id: string;
  dataset_id: string;
  base_model: string;
  method: FineTuneMethod;
  status: JobStatus;
  progress_pct: number;
  hyperparameters: Record<string, unknown>;
  metrics: {
    latest?: Record<string, number>;
    history?: Array<Record<string, number>>;
  };
  artifact_uri: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export async function registerDataset(
  payload: DatasetRegisterRequest,
): Promise<DatasetResponse> {
  return apiRequest<DatasetResponse>("/api/v1/training/datasets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function submitTrainingJob(
  payload: TrainingJobCreate,
): Promise<TrainingJobResponse> {
  return apiRequest<TrainingJobResponse>("/api/v1/training/jobs", {
    method: "POST",
    body: JSON.stringify(payload),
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