import type { ModelResponse } from "../api/types";

interface ModelListProps {
  models: ModelResponse[];
  loading: boolean;
}

export function ModelList({ models, loading }: ModelListProps) {
  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <h2 className="text-lg font-semibold text-slate-900">Registered Models</h2>
      {loading ? (
        <p className="text-xs text-slate-500">Loading models from PostgreSQL...</p>
      ) : models.length === 0 ? (
        <p className="text-xs text-slate-500">
          No models in PostgreSQL yet. Select a provider and register a model on the left.
        </p>
      ) : (
        <div className="flex flex-col gap-2">
          {models.map((m) => (
            <div key={m.id} className="rounded border p-3 text-xs">
              <div className="flex items-center justify-between font-semibold text-slate-900">
                <span>{m.display_name}</span>
                <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[11px] text-indigo-700">
                  {m.model_identifier}
                </span>
              </div>
              <div className="mt-1 font-mono text-[11px] text-slate-500">
                Model ID: {m.id} • Cost: ${m.input_cost_per_1k}/1k in, ${m.output_cost_per_1k}/1k out
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}