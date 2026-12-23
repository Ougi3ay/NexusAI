import { useEffect, useState, type FormEvent } from "react";
import { Badge, Button, Card, Field, Input, Select } from "@/components/ui";
import type {
  DatasetResponse,
  StartTrainingJobRequest,
  TrainingJobResponse,
  TrainingMethod,
} from "../api/types";

interface TrainingJobCardProps {
  datasets: DatasetResponse[];
  selectedDataset: DatasetResponse | null;
  activeJob: TrainingJobResponse | null;
  submitting: boolean;
  cancelling: boolean;
  onSelectDataset: (ds: DatasetResponse | null) => void;
  onSubmit: (payload: StartTrainingJobRequest) => Promise<TrainingJobResponse | null>;
  onCancel: () => void;
}

const JOB_STATUS_TONE: Record<string, "neutral" | "accent" | "success" | "danger"> = {
  queued: "neutral",
  running: "accent",
  completed: "success",
  failed: "danger",
  cancelled: "neutral",
};

export function TrainingJobCard({
  datasets,
  selectedDataset,
  activeJob,
  submitting,
  cancelling,
  onSelectDataset,
  onSubmit,
  onCancel,
}: TrainingJobCardProps) {
  const [baseModel, setBaseModel] = useState("meta-llama/Llama-3.1-8B");
  const [method, setMethod] = useState<TrainingMethod>("sft");
  const [epochs, setEpochs] = useState(3);
  const [datasetId, setDatasetId] = useState(selectedDataset?.id ?? "");

  useEffect(() => {
    if (selectedDataset?.id) {
      setDatasetId(selectedDataset.id);
    }
  }, [selectedDataset?.id]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!datasetId || submitting) return;
    await onSubmit({
      dataset_id: datasetId,
      base_model: baseModel.trim(),
      method,
      hyperparameters: { epochs },
    });
  };

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex items-center gap-2.5">
        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-white text-xs font-semibold text-black">
          2
        </span>
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Dispatch Training Job
          </h2>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Queue a fine-tuning or evaluation run on Redis.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3.5">
        <Field htmlFor="training-dataset" label="Dataset">
          <Select
            id="training-dataset"
            value={datasetId}
            onChange={(e) => {
              const nextId = e.target.value;
              setDatasetId(nextId);
              onSelectDataset(datasets.find((d) => d.id === nextId) ?? null);
            }}
            className="pr-9"
            required
          >
            <option value="" disabled>
              Select dataset...
            </option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.row_count} rows)
              </option>
            ))}
          </Select>
        </Field>

        <Field htmlFor="training-base-model" label="Base model">
          <Input
            id="training-base-model"
            type="text"
            value={baseModel}
            onChange={(e) => setBaseModel(e.target.value)}
            placeholder="Base model identifier"
            className="font-mono"
            required
          />
        </Field>

        <div className="grid grid-cols-2 gap-3">
          <Field htmlFor="training-method" label="Method">
            <Select
              id="training-method"
              value={method}
              onChange={(e) => setMethod(e.target.value as TrainingMethod)}
              className="pr-9"
            >
              <option value="sft">SFT</option>
              <option value="dpo">DPO</option>
              <option value="eval">Eval</option>
            </Select>
          </Field>

          <Field htmlFor="training-epochs" label="Epochs">
            <Input
              id="training-epochs"
              type="number"
              min={1}
              max={50}
              value={epochs}
              onChange={(e) => setEpochs(Number(e.target.value))}
              className="tabular-nums"
            />
          </Field>
        </div>

        <Button
          type="submit"
          variant="primary"
          loading={submitting}
          disabled={!datasetId || submitting}
          className="mt-1 self-start"
        >
          {submitting ? "Queueing..." : "Submit Training Job"}
        </Button>
      </form>

      {activeJob && (
        <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-950/80 p-4 text-xs">
          <div className="flex items-center justify-between gap-2">
            <Badge tone={JOB_STATUS_TONE[activeJob.status] ?? "neutral"} dot>
              {activeJob.status}
            </Badge>
            <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-slate-400">
              {activeJob.id.slice(0, 8)}
            </span>
          </div>

          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-[11px]">
            <dt className="text-slate-500">Model</dt>
            <dd className="truncate font-mono text-slate-200">{activeJob.base_model}</dd>
            <dt className="text-slate-500">Method</dt>
            <dd className="font-mono uppercase text-slate-200">{activeJob.method}</dd>
          </dl>

          {activeJob.error_message && (
            <div className="rounded-lg border border-rose-900/70 bg-rose-950/50 p-2.5 text-rose-200">
              {activeJob.error_message}
            </div>
          )}

          {["queued", "running"].includes(activeJob.status) && (
            <div className="pt-1">
              <Button
                size="sm"
                variant="danger"
                loading={cancelling}
                onClick={onCancel}
              >
                {cancelling ? "Cancelling..." : "Cancel Job"}
              </Button>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}