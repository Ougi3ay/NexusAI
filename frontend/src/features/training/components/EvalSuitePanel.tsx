import { useState, type FormEvent } from "react";
import type { EvalCaseInput, EvalRunRequest, EvalRunResponse } from "../api/types";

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

interface EvalSuitePanelProps {
  result: EvalRunResponse | null;
  running: boolean;
  onValidationError: (message: string) => void;
  onSubmit: (payload: EvalRunRequest) => Promise<void>;
}

export function EvalSuitePanel({
  result,
  running,
  onValidationError,
  onSubmit,
}: EvalSuitePanelProps) {
  const [suiteName, setSuiteName] = useState("production-regression-v1");
  const [evalCasesJson, setEvalCasesJson] = useState(SAMPLE_EVAL_CASES_JSON);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (running) return;

    let parsedCases: EvalCaseInput[];
    try {
      const parsed = JSON.parse(evalCasesJson) as unknown;
      if (!Array.isArray(parsed)) {
        throw new Error("Cases must be a JSON array");
      }
      parsedCases = parsed as EvalCaseInput[];
    } catch {
      onValidationError("Evaluation cases must be a valid JSON array.");
      return;
    }

    await onSubmit({
      suite_name: suiteName.trim(),
      cases: parsedCases,
    });
  };

  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <h2 className="text-lg font-semibold">3. Groundedness &amp; Budget Evaluation Suite</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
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
            disabled={running}
            className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {running ? "Evaluating..." : "Run Eval Suite"}
          </button>
        </div>
        <textarea
          rows={5}
          value={evalCasesJson}
          onChange={(e) => setEvalCasesJson(e.target.value)}
          className="rounded border bg-slate-950 p-3 font-mono text-xs text-slate-100"
        />
      </form>

      {result && (
        <div className="mt-2 flex flex-col gap-2 border-t pt-3 text-xs">
          <div className="font-semibold text-slate-900">
            Suite: {result.suite_name} — Passed {result.passed_cases}/{result.total_cases} (
            {(result.pass_rate * 100).toFixed(0)}%)
          </div>
          {result.results.map((r) => (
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
  );
}