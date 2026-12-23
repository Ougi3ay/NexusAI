import { Badge, Button, Card } from "@/components/ui";
import type { ProviderResponse } from "../api/types";

interface ProviderListProps {
  providers: ProviderResponse[];
  loading: boolean;
  checkingHealthId: string | null;
  onRefresh: () => void;
  onHealthCheck: (providerId: string) => void;
}

export function ProviderList({
  providers,
  loading,
  checkingHealthId,
  onRefresh,
  onHealthCheck,
}: ProviderListProps) {
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Configured Providers
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {providers.length} connected in PostgreSQL
          </p>
        </div>
        <Button size="sm" variant="secondary" onClick={onRefresh} disabled={loading}>
          {loading ? "Refreshing..." : "Refresh"}
        </Button>
      </div>

      {loading ? (
        <div className="space-y-2">
          <div className="h-16 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800/70" />
          <div className="h-16 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800/70" />
        </div>
      ) : providers.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          No providers configured yet. Add one on the left to store its encrypted API key.
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {providers.map((p) => (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200/90 bg-slate-50/60 px-3.5 py-3 text-xs dark:border-slate-800 dark:bg-slate-950/60"
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-slate-900 capitalize dark:text-slate-100">
                    {p.name}
                  </span>
                  <Badge tone={p.is_healthy ? "success" : "danger"} dot>
                    {p.is_healthy ? "Healthy" : "Unhealthy"}
                  </Badge>
                  {!p.is_active && <Badge tone="neutral">Inactive</Badge>}
                </div>
                <div className="mt-1 truncate font-mono text-[11px] text-slate-500 dark:text-slate-400">
                  {p.base_url ?? "Default endpoint"} · {p.id.slice(0, 8)}
                </div>
              </div>

              <Button
                size="sm"
                variant="secondary"
                loading={checkingHealthId === p.id}
                onClick={() => onHealthCheck(p.id)}
                className="shrink-0"
              >
                {checkingHealthId === p.id ? "Checking..." : "Health Check"}
              </Button>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}