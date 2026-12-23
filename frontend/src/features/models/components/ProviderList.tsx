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
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">Configured Providers</h2>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded border px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>
      {loading ? (
        <p className="text-xs text-slate-500">Loading providers from PostgreSQL...</p>
      ) : providers.length === 0 ? (
        <p className="text-xs text-slate-500">
          No providers in PostgreSQL yet. Create a provider on the left to store its encrypted API key.
        </p>
      ) : (
        <div className="flex flex-col gap-2">
          {providers.map((p) => (
            <div
              key={p.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border px-3 py-2.5 text-xs"
            >
              <div>
                <div className="font-semibold text-slate-900">
                  {p.name}{" "}
                  <span
                    className={`ml-1.5 rounded px-1.5 py-0.5 text-[11px] ${
                      p.is_healthy
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-red-50 text-red-700"
                    }`}
                  >
                    {p.is_healthy ? "Healthy" : "Unhealthy"}
                  </span>
                </div>
                <div className="mt-0.5 font-mono text-[11px] text-slate-500">
                  ID: {p.id}
                  {p.base_url ? ` • ${p.base_url}` : ""}
                </div>
              </div>
              <button
                type="button"
                disabled={checkingHealthId === p.id}
                onClick={() => onHealthCheck(p.id)}
                className="rounded border px-2.5 py-1 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                {checkingHealthId === p.id ? "Checking..." : "Health Check"}
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}