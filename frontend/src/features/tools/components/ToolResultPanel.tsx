import { Badge, Card, CodeBlock } from "@/components/ui";
import type { ToolCallResult } from "../api/types";

interface ToolResultPanelProps {
  result: ToolCallResult;
}

export function ToolResultPanel({ result }: ToolResultPanelProps) {
  const formattedOutput =
    result.output === undefined || result.output === null
      ? null
      : typeof result.output === "string"
        ? result.output
        : JSON.stringify(result.output, null, 2);

  return (
    <Card className="flex flex-col gap-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-slate-900 dark:text-slate-100">Execution Result</span>
          <Badge tone={result.ok ? "success" : "danger"} dot>
            {result.ok ? "ok" : "error"}
          </Badge>
        </div>
        <Badge tone="neutral">Duration: {result.duration_ms.toFixed(1)} ms</Badge>
      </div>

      {result.error && (
        <div
          role="alert"
          className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200"
        >
          {result.error}
        </div>
      )}

      {formattedOutput !== null && (
        <CodeBlock className="language-json">{formattedOutput}</CodeBlock>
      )}
    </Card>
  );
}