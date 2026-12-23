import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/libs/api/client";
import {
  cancelTrainingJob,
  getTrainingJob,
  listDatasets,
  listTrainingJobs,
  registerDataset,
  runEvalSuite,
  submitTrainingJob,
} from "../api/client";
import type {
  CreateDatasetRequest,
  DatasetResponse,
  EvalRunRequest,
  EvalRunResponse,
  StartTrainingJobRequest,
  TrainingJobResponse,
} from "../api/types";

export function useTrainingEvals() {
  const [datasets, setDatasets] = useState<DatasetResponse[]>([]);
  const [dataset, setDataset] = useState<DatasetResponse | null>(null);
  const [jobs, setJobs] = useState<TrainingJobResponse[]>([]);
  const [activeJob, setActiveJob] = useState<TrainingJobResponse | null>(null);
  const [evalResult, setEvalResult] = useState<EvalRunResponse | null>(null);

  const [registering, setRegistering] = useState(false);
  const [submittingJob, setSubmittingJob] = useState(false);
  const [cancellingJob, setCancellingJob] = useState(false);
  const [runningEval, setRunningEval] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mountedRef = useRef(true);
  const activeJobId = activeJob?.id ?? null;
  const activeJobStatus = activeJob?.status ?? null;

  useEffect(() => {
    mountedRef.current = true;
    Promise.all([listDatasets(), listTrainingJobs(20)])
      .then(([ds, jobList]) => {
        if (!mountedRef.current) return;
        setDatasets(ds);
        if (ds.length > 0) setDataset((prev) => prev ?? ds[0]);
        setJobs(jobList);
        if (jobList.length > 0) setActiveJob((prev) => prev ?? jobList[0]);
      })
      .catch(() => {
        // Optional initial hydration; errors surface on explicit actions
      });

    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!activeJobId || !activeJobStatus || !["queued", "running"].includes(activeJobStatus)) {
      return;
    }

    const timer = window.setInterval(() => {
      getTrainingJob(activeJobId)
        .then((updated) => {
          if (!mountedRef.current) return;
          setActiveJob(updated);
          setJobs((prev) => prev.map((j) => (j.id === updated.id ? updated : j)));
        })
        .catch(() => {
          // Keep polling quietly on transient network errors
        });
    }, 2500);

    return () => window.clearInterval(timer);
  }, [activeJobId, activeJobStatus]);

  const handleRegisterDataset = useCallback(
    async (payload: CreateDatasetRequest) => {
      if (registering) return null;
      setError(null);
      setRegistering(true);
      try {
        const created = await registerDataset(payload);
        if (!mountedRef.current) return created;
        setDataset(created);
        setDatasets((prev) => [created, ...prev]);
        return created;
      } catch (err) {
        if (!mountedRef.current) return null;
        setError(err instanceof ApiError ? err.message : "Dataset validation failed");
        return null;
      } finally {
        if (mountedRef.current) setRegistering(false);
      }
    },
    [registering],
  );

  const handleLaunchJob = useCallback(
    async (payload: StartTrainingJobRequest) => {
      if (submittingJob) return null;
      setError(null);
      setSubmittingJob(true);
      try {
        const job = await submitTrainingJob(payload);
        if (!mountedRef.current) return job;
        setActiveJob(job);
        setJobs((prev) => [job, ...prev]);
        return job;
      } catch (err) {
        if (!mountedRef.current) return null;
        setError(err instanceof ApiError ? err.message : "Failed to submit training job");
        return null;
      } finally {
        if (mountedRef.current) setSubmittingJob(false);
      }
    },
    [submittingJob],
  );

  const handleCancelJob = useCallback(async () => {
    if (!activeJobId || cancellingJob) return;
    setError(null);
    setCancellingJob(true);
    try {
      const cancelled = await cancelTrainingJob(activeJobId);
      if (!mountedRef.current) return;
      setActiveJob(cancelled);
      setJobs((prev) => prev.map((j) => (j.id === cancelled.id ? cancelled : j)));
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err instanceof ApiError ? err.message : "Failed to cancel job");
    } finally {
      if (mountedRef.current) setCancellingJob(false);
    }
  }, [activeJobId, cancellingJob]);

  const handleRunEval = useCallback(
    async (payload: EvalRunRequest) => {
      if (runningEval) return;
      setError(null);
      setRunningEval(true);
      try {
        const res = await runEvalSuite(payload);
        if (!mountedRef.current) return;
        setEvalResult(res);
      } catch (err) {
        if (!mountedRef.current) return;
        setError(err instanceof ApiError ? err.message : "Evaluation suite failed");
      } finally {
        if (mountedRef.current) setRunningEval(false);
      }
    },
    [runningEval],
  );

  return {
    datasets,
    dataset,
    setDataset,
    jobs,
    activeJob,
    setActiveJob,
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
  };
}