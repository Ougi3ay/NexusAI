import { useMemo, useState } from "react";
import { Badge, Button, Card, Input } from "@/components/ui";
import type { ModelResponse, ProviderResponse } from "../api/types";

interface ModelListProps {
  models: ModelResponse[];
  providers?: ProviderResponse[];
  loading: boolean;
}

export function ModelList({ models, providers = [], loading }: ModelListProps) {
  const [query, setQuery] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const providerNameById = useMemo(
    () => new Map(providers.map((p) => [p.id, p.name])),
    [providers],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return models;
    return models.filter(
      (m) =>
        m.display_name.toLowerCase().includes(q) ||
        m.model_identifier.toLowerCase().includes(q),
    );
  }, [models, query]);

  const handleCopyId = async (id: string) => {
    try {
      await navigator.clipboard.writeText(id);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1400);
    } catch {
      // Ignore clipboard errors
    }
  };

  return (
    <Card className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Registered Models
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {filtered.length} of {models.length} available in chat selector
          </p>
        </div>
        {models.length > 2 && (
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter models..."
            className="w-48 px-3 py-1.5 text-xs"
          />
        )}
      </div>

      {loading ? (
        <div className="space-y-2">
          <div className="h-20 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800/70" />
          <div className="h-20 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800/70" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          {models.length === 0
            ? "No models registered yet. Select a provider and register one on the left."
            : "No models match your filter."}
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {filtered.map((m) => {
            const caps = Object.entries(m.capabilities ?? {})
              .filter(([, v]) => v === true)
              .map(([k]) => k);
            const providerLabel = providerNameById.get(m.provider_id);

            return (
              <div
                key={m.id}
                className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/60"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                      {m.display_name}
                    </span>
                    {providerLabel && (
                      <Badge tone="neutral" className="capitalize">
                        {providerLabel}
                      </Badge>
                    )}
                  </div>
                  <Badge tone="accent" className="font-mono">
                    {m.model_identifier}
                  </Badge>
                </div>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
                  <span>
                    ${m.input_cost_per_1k}/1k in · ${m.output_cost_per_1k}/1k out
                  </span>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => void handleCopyId(m.id)}
                    className="px-1.5 py-0.5 font-mono text-[11px] text-slate-500"
                    title={m.id}
                  >
                    {copiedId === m.id ? "Copied ID" : `ID: ${m.id.slice(0, 8)}…`}
                  </Button>
                </div>

                {caps.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {caps.map((cap) => (
                      <Badge key={cap} tone="neutral" className="rounded-md px-1.5 py-0.5 text-[10px]">
                        {cap}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}