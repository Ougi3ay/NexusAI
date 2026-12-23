import type { InterruptPayload } from "../api/types";

interface InterruptCardProps {
  interrupt: InterruptPayload;
  loading: boolean;
  onDecision: (approved: boolean) => void;
}

export function InterruptCard({ interrupt, loading, onDecision }: InterruptCardProps) {
  return (
    <div className="animate-msg-enter rounded-2xl border border-amber-300 bg-amber-50 p-4 dark:border-amber-700/60 dark:bg-amber-950/30">
      <div className="text-sm font-semibold text-amber-950 dark:text-amber-200">
        Approval Required: <code>{interrupt.tool_name}</code>
      </div>
      {interrupt.reason && (
        <p className="mt-1 text-xs text-amber-900 dark:text-amber-300/90">{interrupt.reason}</p>
      )}
      <pre className="mt-2 overflow-x-auto rounded-xl bg-amber-100/80 p-3 text-xs text-amber-950 dark:bg-slate-900 dark:text-amber-200">
        {JSON.stringify(interrupt.arguments, null, 2)}
      </pre>
      <div className="mt-3 flex gap-2">
        <button
          type="button"
          disabled={loading}
          onClick={() => onDecision(true)}
          className="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          Approve &amp; Resume
        </button>
        <button
          type="button"
          disabled={loading}
          onClick={() => onDecision(false)}
          className="rounded-xl bg-red-600 px-3.5 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
        >
          Reject
        </button>
      </div>
    </div>
  );
}