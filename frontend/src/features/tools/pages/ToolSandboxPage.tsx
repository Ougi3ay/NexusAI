import type { FormEvent } from "react";
import { ToolResultPanel } from "../components/ToolResultPanel";
import { ToolSelectorCard } from "../components/ToolSelectorCard";
import { useToolRunner } from "../hooks/useToolRunner";

export function ToolSandboxRunner() {
  const {
    tools,
    selectedTool,
    selectedName,
    argsJson,
    setArgsJson,
    approved,
    setApproved,
    running,
    result,
    error,
    selectTool,
    runSelectedTool,
  } = useToolRunner();

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void runSelectedTool();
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

      <form onSubmit={handleSubmit} className="flex flex-col gap-4 rounded-lg border bg-white p-5">
        <ToolSelectorCard
          tools={tools}
          selectedTool={selectedTool}
          selectedName={selectedName}
          onSelect={selectTool}
        />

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

        {selectedTool?.requires_approval && (
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={approved}
              onChange={(e) => setApproved(e.target.checked)}
            />
            <span>
              Acknowledge approval gate (<code>approved: true</code> — resumed via{" "}
              <code>/api/v1/agent/resume</code>)
            </span>
          </label>
        )}

        <button
          type="submit"
          disabled={running || !selectedName}
          className="self-start rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {running ? "Executing..." : "Run Tool"}
        </button>
      </form>

      {result && <ToolResultPanel result={result} />}
    </div>
  );
}