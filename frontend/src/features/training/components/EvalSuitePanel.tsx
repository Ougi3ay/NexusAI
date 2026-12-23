import { useState, type FormEvent } from "react";
import { Badge, Button, Card, Field, Input } from "@/components/ui";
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

const JSON_TEXTAREA_CLASS =
  "w-full rounded-xl border border-slate-800 bg-[#272822] p-3.5 font-mono text-xs leading-relaxed text-slate-100 outline-none transition focus:border-indigo-500 disabled:opacity-60";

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
    <Card className="flex flex-col gap-3.5">
      <div className="flex items-center gap-2">
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-900 text-[11px] font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
          3
        </span>
        <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
          Groundedness &amp; Budget Evaluation Suite
        </h2>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex gap-2">
          <Input
            type="text"
            value={suiteName}
            onChange={(e) => setSuiteName(e.target.value)}
            className="flex-1 font-mono"
            required
          />
          <Button type="submit" variant="primary" loading={running} className="shrink-0">
            {running ? "Evaluating..." : "Run Eval Suite"}
          </Button>
        </div>

        <Field htmlFor="eval-cases-json" label="Evaluation cases (JSON)">
          <textarea
            id="eval-cases-json"
            rows={5}
            value={evalCasesJson}
            onChange={(e) => setEvalCasesJson(e.target.value)}
            className={JSON_TEXTAREA_CLASS}
          />
        </Field>
      </form>

      {result && (
        <div className="mt-2 flex flex-col gap-2.5 border-t border-slate-200 pt-3.5 text-xs dark:border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-slate-900 tabular-nums dark:text-slate-100">
            <span>Suite: {result.suite_name}</span>
            <Badge tone={result.pass_rate >= 0.8 ? "success" : "warning"}>
              Passed {result.passed_cases}/{result.total_cases} (
              {(result.pass_rate * 100).toFixed(0)}%)
            </Badge>
          </div>
          {result.results.map((r) => (
            <div
              key={r.case_id}
              className={`rounded-xl border p-3 ${
                r.passed
                  ? "border-emerald-200 bg-emerald-50/60 text-emerald-950 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
                  : "border-rose-200 bg-rose-50/60 text-rose-950 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200"
              }`}
            >
              <div className="flex items-center justify-between gap-2 font-medium">
                <span className="font-mono">{r.case_id}</span>
                <Badge tone={r.passed ? "success" : "danger"}>{r.passed ? "PASS" : "FAIL"}</Badge>
              </div>
              {r.reasons.length > 0 && (
                <ul className="mt-1.5 list-disc pl-4">
                  {r.reasons.map((reason, i) => (
                    <li key={i}>{reason}</li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}