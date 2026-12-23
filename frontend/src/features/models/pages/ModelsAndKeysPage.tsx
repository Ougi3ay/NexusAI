import { useState } from "react";
import { Button, Card } from "@/components/ui";
import { ModelList } from "../components/ModelList";
import { ModelRegisterForm } from "../components/ModelRegisterForm";
import { ProviderForm } from "../components/ProviderForm";
import { ProviderList } from "../components/ProviderList";
import { useModelsCatalog } from "../hooks/useModelsCatalog";

export function ModelsAndKeysWorkspace() {
  const {
    providers,
    models,
    loading,
    savingProvider,
    savingModel,
    checkingHealthId,
    banner,
    error,
    loadCatalog,
    addProvider,
    runHealthCheck,
    addModel,
  } = useModelsCatalog();

  const [preferredProviderId, setPreferredProviderId] = useState<string | undefined>(undefined);
  const [dismissedBanner, setDismissedBanner] = useState(false);

  const healthyCount = providers.filter((p) => p.is_healthy).length;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-5 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Models &amp; Provider Keys
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Manage encrypted upstream credentials, health checks, and models available in Chat.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs tabular-nums">
          <Card className="px-3 py-1.5 shadow-none">
            <span className="text-slate-500 dark:text-slate-400">Providers: </span>
            <span className="font-semibold text-slate-900 dark:text-slate-100">
              {healthyCount}/{providers.length} healthy
            </span>
          </Card>
          <Card className="px-3 py-1.5 shadow-none">
            <span className="text-slate-500 dark:text-slate-400">Models: </span>
            <span className="font-semibold text-slate-900 dark:text-slate-100">
              {models.length}
            </span>
          </Card>
        </div>
      </div>

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-200">
          <span>{error}</span>
          <Button size="sm" variant="danger" onClick={() => void loadCatalog()}>
            Retry
          </Button>
        </div>
      )}

      {banner && !dismissedBanner && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-200">
          <span>{banner}</span>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setDismissedBanner(true)}
            className="px-1.5 py-0.5 text-emerald-700 hover:bg-emerald-200/60 dark:text-emerald-300 dark:hover:bg-emerald-900/60"
          >
            ×
          </Button>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="flex flex-col gap-6 lg:col-span-5">
          <ProviderForm
            saving={savingProvider}
            onSubmit={async (payload) => {
              setDismissedBanner(false);
              const created = await addProvider(payload);
              if (created) {
                setPreferredProviderId(created.id);
              }
            }}
          />

          <ModelRegisterForm
            providers={providers}
            preferredProviderId={preferredProviderId}
            saving={savingModel}
            onSubmit={async (payload) => {
              setDismissedBanner(false);
              await addModel(payload);
            }}
          />
        </div>

        <div className="flex flex-col gap-6 lg:col-span-7">
          <ProviderList
            providers={providers}
            loading={loading}
            checkingHealthId={checkingHealthId}
            onRefresh={() => void loadCatalog()}
            onHealthCheck={(id) => {
              setDismissedBanner(false);
              void runHealthCheck(id);
            }}
          />

          <ModelList models={models} providers={providers} loading={loading} />
        </div>
      </div>
    </div>
  );
}