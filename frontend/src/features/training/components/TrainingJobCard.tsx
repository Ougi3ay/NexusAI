import { useEffect, useState, type FormEvent } from "react";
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
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <h2 className="text-lg font-semibold">2. Dispatch Training Job</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <select
          value={datasetId}
          onChange={(e) => {
            const nextId = e.target.value;
            setDatasetId(nextId);
            onSelectDataset(datasets.find((d) => d.id === nextId) ?? null);
          }}
          className="rounded border px-3 py-2 text-sm"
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
        </select>

        <input
          type="text"
          value={baseModel}
          onChange={(e) => setBaseModel(e.target.value)}
          placeholder="Base model identifier"
          className="rounded border px-3 py-2 text-sm"
          required
        />
        <div className="grid grid-cols-2 gap-3">
          <select
            value={method}
            onChange={(e) => setMethod(e.target.value as TrainingMethod)}
            className="rounded border px-3 py-2 text-sm"
          >
            <option value="sft">SFT</option>
            <option value="dpo">DPO</option>
            <option value="eval">Eval</option>
          </select>
          <input
            type="number"
            min={1}
            max={50}
            value={epochs}
            onChange={(e) => setEpochs(Number(e.target.value))}
            className="rounded border px-3 py-2 text-sm"
            title="Epochs"
          />
        </div>

        <button
          type="submit"
          disabled={!datasetId || submitting}
          className="self-start rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {submitting ? "Queueing..." : "Submit Training Job"}
        </button>
      </form>

      {activeJob && (
        <div className="mt-2 flex flex-col gap-2 rounded border bg-slate-50 p-4 text-xs">
          <div className="flex items-center justify-between">
            <span>
              Status: <strong className="uppercase">{activeJob.status}</strong>
            </span>
            <span className="font-mono text-[11px] text-slate-500">
              {activeJob.id.slice(0, 8)}
            </span>
          </div>
          <div className="font-mono text-[11px] text-slate-600">
            Model: {activeJob.base_model} • Method: {activeJob.method}
          </div>
          {activeJob.error_message && (
            <div className="rounded border border-red-200 bg-red-50 p-2 text-red-700">
              {activeJob.error_message}
            </div>
          )}
          {["queued", "running"].includes(activeJob.status) && (
            <button
              type="button"
              disabled={cancelling}
              onClick={onCancel}
              className="mt-1 self-start rounded border border-red-300 bg-white px-3 py-1 text-red-700 hover:bg-red-50 disabled:opacity-50"
            >
              {cancelling ? "Cancelling..." : "Cancel Job"}
            </button>
          )}
        </div>
      )}
    </section>
  );
}