import type { ToolCallResult } from "../api/types";

interface ToolResultPanelProps {
  result: ToolCallResult;
}

export function ToolResultPanel({ result }: ToolResultPanelProps) {
  return (
    <div className="rounded-lg border bg-white p-5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3">
        <span className="font-semibold text-slate-900">
          Status:{" "}
          <code
            className={`rounded px-2 py-0.5 ${
              result.ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"
            }`}
          >
            {result.ok ? "ok" : "error"}
          </code>
        </span>
        <span className="text-slate-500">Duration: {result.duration_ms.toFixed(1)} ms</span>
      </div>

      {result.error && (
        <div className="mt-3 rounded border border-amber-300 bg-amber-50 p-3 text-amber-900">
          {result.error}
        </div>
      )}

      {result.output !== undefined && result.output !== null && (
        <pre className="mt-3 overflow-x-auto rounded bg-slate-950 p-3 font-mono text-slate-100">
          {typeof result.output === "string"
            ? result.output
            : JSON.stringify(result.output, null, 2)}
        </pre>
      )}
    </div>
  );
}