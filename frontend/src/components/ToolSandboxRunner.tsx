import { useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import {
  executeTool,
  listTools,
  type ToolExecutionResult,
  type ToolMetadata,
} from "../api/tools";

const DEFAULT_PAYLOADS: Record<string, string> = {
  python_sandbox: JSON.stringify(
    { code: "result = sum(x * x for x in range(1, 6))\nprint(result)" },
    null,
    2,
  ),
  http_request: JSON.stringify(
    { method: "GET", url: "https://httpbin.org/get" },
    null,
    2,
  ),
};

export function ToolSandboxRunner() {
  const [tools, setTools] = useState<ToolMetadata[]>([]);
  const [selectedName, setSelectedName] = useState<string>("");
  const [argsJson, setArgsJson] = useState<string>("{}");
  const [approved, setApproved] = useState<boolean>(false);
  const [running, setRunning] = useState<boolean>(false);
  const [result, setResult] = useState<ToolExecutionResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listTools()
      .then((items) => {
        if (!active) return;
        setTools(items);
        if (items.length > 0) {
          const first = items[0];
          setSelectedName(first.name);
          setArgsJson(DEFAULT_PAYLOADS[first.name] ?? "{}");
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : "Failed to load tool registry");
      });
    return () => {
      active = false;
    };
  }, []);

  const selectedTool = tools.find((t) => t.name === selectedName) ?? null;

  const handleSelectTool = (name: string) => {
    setSelectedName(name);
    setResult(null);
    setError(null);
    setArgsJson(DEFAULT_PAYLOADS[name] ?? "{}");
  };

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedName || running) return;

    setError(null);
    setResult(null);

    let parsedArgs: Record<string, unknown>;
    try {
      parsedArgs = JSON.parse(argsJson) as Record<string, unknown>;
    } catch {
      setError("Arguments must be valid JSON.");
      return;
    }

    setRunning(true);
    try {
      const execResult = await executeTool({
        tool_name: selectedName,
        arguments: parsedArgs,
        approved,
      });
      setResult(execResult);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Tool execution request failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-5 p-6">
      <div>
        <h1 className="text-xl font-semibold">Tool Sandbox &amp; Audit Runner</h1>
        <p className="text-xs text-slate-500">
          Execute registered tools against RBAC policies, HITL approval gates, and audit logging.
        </p>
      </div>

      {error && (
        <div className="rounded border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleRun} className="flex flex-col gap-4 rounded-lg border bg-white p-5">
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold uppercase text-slate-500">Select Tool</label>
          <select
            value={selectedName}
            onChange={(e) => handleSelectTool(e.target.value)}
            className="rounded border px-3 py-2 text-sm"
          >
            {tools.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name} ({t.permission_policy.risk_level} risk)
              </option>
            ))}
          </select>
        </div>

        {selectedTool && (
          <div className="rounded bg-slate-50 p-3 text-xs text-slate-700">
            <p className="font-medium text-slate-900">{selectedTool.description}</p>
            <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-slate-600">
              <span>Risk: {selectedTool.permission_policy.risk_level}</span>
              <span>
                Requires Approval:{" "}
                {selectedTool.permission_policy.requires_approval ? "Yes" : "No"}
              </span>
              <span>Timeout: {selectedTool.timeout_seconds}s</span>
              <span>Allowed Roles: {selectedTool.permission_policy.allowed_roles.join(", ")}</span>
            </div>
          </div>
        )}

        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold uppercase text-slate-500">
            Arguments (JSON)
          </label>
          <textarea
            rows={6}
            value={argsJson}
            onChange={(e) => setArgsJson(e.target.value)}
            className="rounded border bg-slate-950 p-3 font-mono text-xs text-emerald-300"
          />
        </div>

        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={approved}
            onChange={(e) => setApproved(e.target.checked)}
          />
          <span>Grant explicit human approval for gated execution (`approved: true`)</span>
        </label>

        <button
          type="submit"
          disabled={running || !selectedName}
          className="self-start rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {running ? "Executing..." : "Run Tool"}
        </button>
      </form>

      {result && (
        <div className="rounded-lg border bg-white p-5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3">
            <span className="font-semibold text-slate-900">
              Status:{" "}
              <code className="rounded bg-slate-100 px-2 py-0.5 text-slate-900">
                {result.status}
              </code>
            </span>
            <span className="text-slate-500">
              Duration: {result.duration_ms.toFixed(1)} ms | Audit ID:{" "}
              <code>{result.audit_log_id ?? "n/a"}</code>
            </span>
          </div>

          {result.error && (
            <div className="mt-3 rounded border border-amber-300 bg-amber-50 p-3 text-amber-900">
              {result.error}
            </div>
          )}

          {result.output && (
            <pre className="mt-3 overflow-x-auto rounded bg-slate-950 p-3 font-mono text-slate-100">
              {JSON.stringify(result.output, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}