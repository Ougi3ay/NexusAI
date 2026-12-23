import { useState, type FormEvent } from "react";
import type { CreateDatasetRequest, DatasetResponse, DatasetSample } from "../api/types";

const SAMPLE_DATASET_JSON = JSON.stringify(
  [
    {
      prompt: "Summarize how Nexus AI isolates ML training workloads.",
      completion: "FastAPI dispatches job IDs over a Redis queue to isolated GPU trainer workers.",
    },
    {
      prompt: "How does hybrid search rank document chunks?",
      completion: "It blends pgvector cosine similarity with PostgreSQL ts_rank_cd full-text scores.",
    },
  ],
  null,
  2,
);

interface DatasetFormProps {
  dataset: DatasetResponse | null;
  registering: boolean;
  onValidationError: (message: string) => void;
  onSubmit: (payload: CreateDatasetRequest) => Promise<DatasetResponse | null>;
}

export function DatasetForm({
  dataset,
  registering,
  onValidationError,
  onSubmit,
}: DatasetFormProps) {
  const [datasetName, setDatasetName] = useState("Nexus Domain SFT v1");
  const [storageUri, setStorageUri] = useState("s3://nexus-artifacts/datasets/sft_v1.jsonl");
  const [samplesJson, setSamplesJson] = useState(SAMPLE_DATASET_JSON);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (registering) return;

    let parsedSamples: DatasetSample[];
    try {
      const parsed = JSON.parse(samplesJson) as unknown;
      if (!Array.isArray(parsed) || parsed.length === 0) {
        throw new Error("Samples must be a non-empty JSON array");
      }
      parsedSamples = parsed as DatasetSample[];
    } catch {
      onValidationError(
        "Dataset samples must be a non-empty JSON array of { prompt, completion } objects.",
      );
      return;
    }

    await onSubmit({
      name: datasetName.trim(),
      format: "jsonl",
      storage_uri: storageUri.trim() || null,
      samples: parsedSamples,
    });
  };

  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <h2 className="text-lg font-semibold">1. Register &amp; Validate Training Dataset</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <input
          type="text"
          value={datasetName}
          onChange={(e) => setDatasetName(e.target.value)}
          placeholder="Dataset name"
          className="rounded border px-3 py-2 text-sm"
          required
        />
        <input
          type="text"
          value={storageUri}
          onChange={(e) => setStorageUri(e.target.value)}
          placeholder="Optional S3 / MinIO URI"
          className="rounded border px-3 py-2 text-sm"
        />
        <textarea
          rows={6}
          value={samplesJson}
          onChange={(e) => setSamplesJson(e.target.value)}
          className="rounded border bg-slate-950 p-3 font-mono text-xs text-slate-100"
        />
        <button
          type="submit"
          disabled={registering}
          className="self-start rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {registering ? "Validating..." : "Validate & Register Dataset"}
        </button>
      </form>

      {dataset && (
        <div className="rounded border border-emerald-300 bg-emerald-50 p-3 text-xs text-emerald-900">
          Validated <strong>{dataset.name}</strong> ({dataset.row_count} rows) — ID:{" "}
          <code>{dataset.id}</code>
        </div>
      )}
    </section>
  );
}