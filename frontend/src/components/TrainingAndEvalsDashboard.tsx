import { useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import { runEvalSuite, type EvalRunResponse } from "../api/evals";
import {
  cancelTrainingJob,
  getTrainingJob,
  registerDataset,
  submitTrainingJob,
  type DatasetResponse,
  type FineTuneMethod,
  type TrainingJobResponse,
} from "../api/training";

const SAMPLE_DATASET_JSON = JSON.stringify(
  [
    {
      instruction: "Summarize how Nexus AI isolates ML training workloads.",
      output: "FastAPI dispatches job IDs over a Redis queue to isolated GPU trainer workers.",
    },
    {
      instruction: "How does hybrid search rank document chunks?",
      output: "It blends pgvector cosine similarity with PostgreSQL ts_rank_cd full-text scores.",
    },
  ],
  null,
  2,
);

const SAMPLE_EVAL_CASES_JSON = JSON.stringify(
  [
    {
      case_id: "rag-grounding-01",
      prompt: "How does Nexus AI combine semantic and keyword retrieval?",
      answer: "Nexus AI blends pgvector cosine similarity with PostgreSQL full-text ranking [1].",
      expected_keywords: ["pgvector", "cosine similarity"],
      require_citations: true,
      max_tokens_allowed: 1024,
      tokens_used: 185,
    },
  ],
  null,
  2,
);

export function TrainingAndEvalsDashboard() {
  // Dataset state
  const [datasetName, setDatasetName] = useState("Nexus Domain SFT v1");
  const [storageUri, setStorageUri] = useState("s3://nexus-artifacts/datasets/sft_v1.jsonl");
  const [samplesJson, setSamplesJson] = useState(SAMPLE_DATASET_JSON);
  const [dataset, setDataset] = useState<DatasetResponse | null>(null);
  const [registering, setRegistering] = useState(false);

  // Training job state
  const [baseModel, setBaseModel] = useState("meta-llama/Llama-3.1-8B");
  const [method, setMethod] = useState<FineTuneMethod>("qlora");
  const [epochs, setEpochs] = useState(3);
  const [activeJob, setActiveJob] = useState<TrainingJobResponse | null>(null);
  const [submittingJob, setSubmittingJob] = useState(false);

  // Evals state
  const [suiteName, setSuiteName] = useState("production-regression-v1");
  const [evalCasesJson, setEvalCasesJson] = useState(SAMPLE_EVAL_CASES_JSON);
  const [evalResult, setEvalResult] = useState<EvalRunResponse | null>(null);
  const [runningEval, setRunningEval] = useState(false);

  const [error, setError] = useState<string | null>(null);

  // Poll queued or running training jobs every 2.5 seconds
  useEffect(() => {
    if (!activeJob || !["queued", "running"].includes(activeJob.status)) {
      return;
    }
    const timer = window.setInterval(() => {
      getTrainingJob(activeJob.id)
        .then((updated) => setActiveJob(updated))
        .catch(() => {
          // Keep polling quietly on transient network errors
        });
    }, 2500);

    return () => window.clearInterval(timer);
  }, [activeJob]);

  const handleRegisterDataset = async (e: FormEvent) => {
    e.preventDefault();
    if (registering) return;
    setError(null);

    let parsedSamples: Array<Record<string, string>>;
    try {
      parsedSamples = JSON.parse(samplesJson) as Array<Record<string, string>>;
      if (!Array.isArray(parsedSamples)) {
        throw new Error("Samples must be a JSON array");
      }
    } catch {
      setError("Dataset samples must be a valid JSON array of instruction/output objects.");
      return;
    }

    setRegistering(true);
    try {
      const created = await registerDataset({
        name: datasetName.trim(),
        storage_uri: storageUri.trim(),
        samples: parsedSamples,
      });
      setDataset(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Dataset validation failed");
    } finally {
      setRegistering(false);
    }
  };

  const handleLaunchJob = async (e: FormEvent) => {
    e.preventDefault();
    if (!dataset || submittingJob) return;
    setError(null);
    setSubmittingJob(true);

    try {
      const job = await submitTrainingJob({
        dataset_id: dataset.id,
        base_model: baseModel.trim(),
        method,
        hyperparameters: { epochs },
      });
      setActiveJob(job);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit training job");
    } finally {
      setSubmittingJob(false);
    }
  };

  const handleCancelJob = async () => {
    if (!activeJob) return;
    setError(null);
    try {
      const cancelled = await cancelTrainingJob(activeJob.id);
      setActiveJob(cancelled);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to cancel job");
    }
  };

  const handleRunEval = async (e: FormEvent) => {
    e.preventDefault();
    if (runningEval) return;
    setError(null);

    let parsedCases: Array<Record<string, unknown>>;
    try {
      parsedCases = JSON.parse(evalCasesJson) as Array<Record<string, unknown>>;
      if (!Array.isArray(parsedCases)) {
        throw new Error("Cases must be a JSON array");
      }
    } catch {
      setError("Evaluation cases must be a valid JSON array.");
      return;
    }

    setRunningEval(true);
    try {
      const res = await runEvalSuite({
        suite_name: suiteName.trim(),
        cases: parsedCases as unknown as Parameters<typeof runEvalSuite>[0]["cases"],
      });
      setEvalResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Evaluation suite failed");
    } finally {
      setRunningEval(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 p-6">
      {error && (
        <div className="rounded border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Top Row: Dataset Validation & Isolated Worker Fine-Tuning */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section className="flex flex-col gap-3 rounded-lg border bg-white p-5 lg:col-span-6">
          <h2 className="text-lg font-semibold">1. Register &amp; Validate Training Dataset</h2>
          <form onSubmit={handleRegisterDataset} className="flex flex-col gap-3">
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
              placeholder="S3 / MinIO URI"
              className="rounded border px-3 py-2 text-sm"
              required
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
              Validated <strong>{dataset.name}</strong> ({dataset.sample_count} samples) — ID:{" "}
              <code>{dataset.id}</code>
            </div>
          )}
        </section>

        <section className="flex flex-col gap-3 rounded-lg border bg-white p-5 lg:col-span-6">
          <h2 className="text-lg font-semibold">2. Dispatch Fine-Tuning Job (Redis Worker)</h2>
          <form onSubmit={handleLaunchJob} className="flex flex-col gap-3">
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
                onChange={(e) => setMethod(e.target.value as FineTuneMethod)}
                className="rounded border px-3 py-2 text-sm"
              >
                <option value="qlora">QLoRA (4-bit)</option>
                <option value="lora">LoRA</option>
                <option value="full">Full Fine-Tune</option>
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
              disabled={!dataset || submittingJob}
              className="self-start rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {submittingJob ? "Queueing..." : "Submit Training Job"}
            </button>
          </form>

          {activeJob && (
            <div className="mt-2 flex flex-col gap-2 rounded border bg-slate-50 p-4 text-xs">
              <div className="flex items-center justify-between">
                <span>
                  Status: <strong className="uppercase">{activeJob.status}</strong>
                </span>
                <span>{activeJob.progress_pct}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded bg-slate-200">
                <div
                  className="h-full bg-indigo-600 transition-all"
                  style={{ width: `${activeJob.progress_pct}%` }}
                />
              </div>
              {activeJob.artifact_uri && (
                <div className="text-emerald-700">
                  Artifact: <code>{activeJob.artifact_uri}</code>
                </div>
              )}
              {["queued", "running"].includes(activeJob.status) && (
                <button
                  type="button"
                  onClick={handleCancelJob}
                  className="mt-1 self-start rounded border border-red-300 bg-white px-3 py-1 text-red-700 hover:bg-red-50"
                >
                  Cancel Job
                </button>
              )}
            </div>
          )}
        </section>
      </div>

      {/* Bottom Row: Deterministic Evaluation Suite */}
      <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
        <h2 className="text-lg font-semibold">3. Groundedness &amp; Budget Evaluation Suite</h2>
        <form onSubmit={handleRunEval} className="flex flex-col gap-3">
          <div className="flex gap-2">
            <input
              type="text"
              value={suiteName}
              onChange={(e) => setSuiteName(e.target.value)}
              className="flex-1 rounded border px-3 py-2 text-sm"
              required
            />
            <button
              type="submit"
              disabled={runningEval}
              className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {runningEval ? "Evaluating..." : "Run Eval Suite"}
            </button>
          </div>
          <textarea
            rows={5}
            value={evalCasesJson}
            onChange={(e) => setEvalCasesJson(e.target.value)}
            className="rounded border bg-slate-950 p-3 font-mono text-xs text-slate-100"
          />
        </form>

        {evalResult && (
          <div className="mt-2 flex flex-col gap-2 border-t pt-3 text-xs">
            <div className="font-semibold text-slate-900">
              Suite: {evalResult.suite_name} — Passed {evalResult.passed_cases}/
              {evalResult.total_cases} ({(evalResult.pass_rate * 100).toFixed(0)}%)
            </div>
            {evalResult.results.map((r) => (
              <div
                key={r.case_id}
                className={`rounded border p-3 ${
                  r.passed
                    ? "border-emerald-200 bg-emerald-50/60 text-emerald-950"
                    : "border-red-200 bg-red-50/60 text-red-950"
                }`}
              >
                <div className="flex items-center justify-between font-medium">
                  <span>{r.case_id}</span>
                  <span>{r.passed ? "PASS" : "FAIL"}</span>
                </div>
                {r.reasons.length > 0 && (
                  <ul className="mt-1 list-disc pl-4">
                    {r.reasons.map((reason, i) => (
                      <li key={i}>{reason}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}