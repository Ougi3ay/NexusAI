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

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 p-6">
      {error && (
        <div className="rounded border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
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