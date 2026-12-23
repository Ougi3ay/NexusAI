import { useState } from "react";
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

  return (
    <div className="mx-auto grid max-w-6xl gap-6 p-6 lg:grid-cols-12">
      {error && (
        <div className="rounded border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 lg:col-span-12">
          {error}
        </div>
      )}

      {banner && (
        <div className="rounded border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm text-emerald-800 lg:col-span-12">
          {banner}
        </div>
      )}

      <div className="flex flex-col gap-6 lg:col-span-5">
        <ProviderForm
          saving={savingProvider}
          onSubmit={async (payload) => {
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
          onHealthCheck={(id) => void runHealthCheck(id)}
        />

        <ModelList models={models} loading={loading} />
      </div>
    </div>
  );
}