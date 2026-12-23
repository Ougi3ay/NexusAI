import { useState, type FormEvent } from "react";
import { Button, Card, Field, Input } from "@/components/ui";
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

const JSON_TEXTAREA_CLASS =
  "w-full rounded-xl border border-slate-800 bg-[#272822] p-3.5 font-mono text-xs leading-relaxed text-slate-100 outline-none transition focus:border-indigo-500 disabled:opacity-60";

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
    <Card className="flex flex-col gap-3.5">
      <div className="flex items-center gap-2">
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-900 text-[11px] font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
          1
        </span>
        <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          Register &amp; Validate Training Dataset
        </h2>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <Field htmlFor="dataset-name" label="Dataset name">
          <Input
            id="dataset-name"
            type="text"
            value={datasetName}
            onChange={(e) => setDatasetName(e.target.value)}
            placeholder="Dataset name"
            required
          />
        </Field>

        <Field htmlFor="dataset-storage-uri" label="Storage URI" hint="Optional">
          <Input
            id="dataset-storage-uri"
            type="text"
            value={storageUri}
            onChange={(e) => setStorageUri(e.target.value)}
            placeholder="Optional S3 / MinIO URI"
          />
        </Field>

        <Field htmlFor="dataset-samples-json" label="Samples (JSONL array)">
          <textarea
            id="dataset-samples-json"
            rows={6}
            value={samplesJson}
            onChange={(e) => setSamplesJson(e.target.value)}
            className={JSON_TEXTAREA_CLASS}
          />
        </Field>

        <Button type="submit" variant="primary" loading={registering} className="mt-1 self-start">
          {registering ? "Validating..." : "Validate & Register Dataset"}
        </Button>
      </form>

      {dataset && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-200">
          Validated <strong>{dataset.name}</strong> ({dataset.row_count} rows) — ID:{" "}
          <code className="font-mono">{dataset.id}</code>
        </div>
      )}
    </Card>
  );
}