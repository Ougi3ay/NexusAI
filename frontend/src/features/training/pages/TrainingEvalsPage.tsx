import { useEffect, useRef } from "react";
import { Badge, Button, useToast } from "@/components/ui";
import { DatasetForm } from "../components/DatasetForm";
import { EvalSuitePanel } from "../components/EvalSuitePanel";
import { TrainingJobCard } from "../components/TrainingJobCard";
import { useTrainingEvals } from "../hooks/useTrainingEvals";

export function TrainingAndEvalsDashboard() {
  const {
    datasets,
    dataset,
    setDataset,
    activeJob,
    evalResult,
    registering,
    submittingJob,
    cancellingJob,
    runningEval,
    error,
    setError,
    handleRegisterDataset,
    handleLaunchJob,
    handleCancelJob,
    handleRunEval,
  } = useTrainingEvals();

  const { toast } = useToast();
  const lastErrorRef = useRef<string | null>(null);

  useEffect(() => {
    if (!error) {
      lastErrorRef.current = null;
      return;
    }
    if (lastErrorRef.current !== error) {
      lastErrorRef.current = error;
      toast({
        tone: "danger",
        title: "Training / Eval error",
        description: error,
      });
    }
  }, [error, toast]);

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Training &amp; Evaluations
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Validate datasets, dispatch SFT/DPO jobs, and run groundedness eval suites.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone="neutral">{datasets.length} datasets</Badge>
          {activeJob && (
            <Badge tone={activeJob.status === "failed" ? "danger" : "accent"} dot>
              Job: {activeJob.status}
            </Badge>
          )}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-200"
        >
          <span className="min-w-0 truncate">{error}</span>
          <Button size="sm" variant="ghost" onClick={() => setError(null)}>
            Dismiss
          </Button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <DatasetForm
            dataset={dataset}
            registering={registering}
            onValidationError={setError}
            onSubmit={handleRegisterDataset}
          />
        </div>

        <div className="lg:col-span-6">
          <TrainingJobCard
            datasets={datasets}
            selectedDataset={dataset}
            activeJob={activeJob}
            submitting={submittingJob}
            cancelling={cancellingJob}
            onSelectDataset={setDataset}
            onSubmit={handleLaunchJob}
            onCancel={() => void handleCancelJob()}
          />
        </div>
      </div>

      <EvalSuitePanel
        result={evalResult}
        running={runningEval}
        onValidationError={setError}
        onSubmit={handleRunEval}
      />
    </div>
  );
}