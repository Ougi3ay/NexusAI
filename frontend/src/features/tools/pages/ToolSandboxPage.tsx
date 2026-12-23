import { useEffect, useRef, type FormEvent } from "react";
import { Badge, Button, Card, Field, useToast } from "@/components/ui";
import { ToolResultPanel } from "../components/ToolResultPanel";
import { ToolSelectorCard } from "../components/ToolSelectorCard";
import { useToolRunner } from "../hooks/useToolRunner";

const JSON_EDITOR_CLASS =
  "w-full rounded-xl border border-slate-800 bg-[#272822] p-3.5 font-mono text-xs leading-relaxed text-emerald-300 outline-none transition focus:border-indigo-500 disabled:opacity-60";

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

  const { toast } = useToast();
  const lastErrorRef = useRef<string | null>(null);
  const lastResultRef = useRef<string | null>(null);

  useEffect(() => {
    if (!error) {
      lastErrorRef.current = null;
      return;
    }
    if (lastErrorRef.current !== error) {
      lastErrorRef.current = error;
      toast({
        tone: "danger",
        title: "Tool execution failed",
        description: error,
      });
    }
  }, [error, toast]);

  useEffect(() => {
    if (!result) return;
    const key = `${selectedName}:${result.duration_ms}:${result.ok}:${result.error ?? ""}`;
    if (lastResultRef.current === key) return;
    lastResultRef.current = key;
    toast({
      tone: result.ok ? "success" : "warning",
      title: result.ok ? `Tool "${selectedName}" succeeded` : `Tool "${selectedName}" returned error`,
      description: result.error ?? `Completed in ${result.duration_ms.toFixed(1)} ms`,
    });
  }, [result, selectedName, toast]);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void runSelectedTool();
  };

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-5 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Tool Sandbox &amp; Audit Runner
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Execute registered tools against RBAC policies, HITL approval gates, and audit logging.
          </p>
        </div>
        <Badge tone="neutral">{tools.length} tools</Badge>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-200"
        >
          <span className="min-w-0 truncate">{error}</span>
          <Button size="sm" variant="danger" onClick={() => void runSelectedTool()}>
            Retry
          </Button>
        </div>
      )}

      <Card>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <ToolSelectorCard
            tools={tools}
            selectedTool={selectedTool}
            selectedName={selectedName}
            onSelect={selectTool}
          />

          <Field htmlFor="tool-args-json" label="Arguments (JSON)">
            <textarea
              id="tool-args-json"
              rows={6}
              value={argsJson}
              onChange={(e) => setArgsJson(e.target.value)}
              className={JSON_EDITOR_CLASS}
            />
          </Field>

          {selectedTool?.requires_approval && (
            <label className="flex items-center gap-2.5 rounded-xl border border-amber-200/80 bg-amber-50/70 px-3.5 py-2.5 text-xs text-amber-950 dark:border-amber-800/60 dark:bg-amber-950/30 dark:text-amber-200">
              <input
                type="checkbox"
                checked={approved}
                onChange={(e) => setApproved(e.target.checked)}
                className="h-4 w-4 rounded border-amber-400 accent-amber-600"
              />
              <span>
                Acknowledge approval gate (
                <code className="rounded bg-amber-100 px-1 py-0.5 dark:bg-slate-900">
                  approved: true
                </code>{" "}
                — resumed via{" "}
                <code className="rounded bg-amber-100 px-1 py-0.5 dark:bg-slate-900">
                  /api/v1/agent/resume
                </code>
                )
              </span>
            </label>
          )}

          <Button
            type="submit"
            variant="primary"
            loading={running}
            disabled={running || !selectedName}
            className="self-start"
          >
            {running ? "Executing..." : "Run Tool"}
          </Button>
        </form>
      </Card>

      {result && <ToolResultPanel result={result} />}
    </div>
  );
}