import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import {
  checkProviderHealth,
  createProvider,
  listModels,
  listProviders,
  registerModel,
  type ModelResponse,
  type ProviderResponse,
} from "../api/models";

export function ModelsAndKeysWorkspace() {
  const [providers, setProviders] = useState<ProviderResponse[]>([]);
  const [models, setModels] = useState<ModelResponse[]>([]);
  const [loading, setLoading] = useState<boolean>(true);

  const [providerName, setProviderName] = useState<string>("openai");
  const [apiKey, setApiKey] = useState<string>("");
  const [baseUrl, setBaseUrl] = useState<string>("");
  const [savingProvider, setSavingProvider] = useState<boolean>(false);
  const [checkingHealthId, setCheckingHealthId] = useState<string | null>(null);

  const [selectedProviderId, setSelectedProviderId] = useState<string>("");
  const [modelIdentifier, setModelIdentifier] = useState<string>("gpt-4o");
  const [displayName, setDisplayName] = useState<string>("GPT-4o Primary");
  const [inputCost, setInputCost] = useState<string>("0.005");
  const [outputCost, setOutputCost] = useState<string>("0.015");
  const [savingModel, setSavingModel] = useState<boolean>(false);

  const [banner, setBanner] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [providerList, modelList] = await Promise.all([listProviders(), listModels()]);
      setProviders(providerList);
      setModels(modelList);
      setSelectedProviderId((prev) => prev || providerList[0]?.id || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load providers and models");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const handleCreateProvider = async (e: FormEvent) => {
    e.preventDefault();
    if (savingProvider) return;

    setError(null);
    setBanner(null);
    setSavingProvider(true);

    try {
      const created = await createProvider({
        name: providerName,
        api_key: apiKey.trim() || null,
        base_url: baseUrl.trim() || null,
      });
      setApiKey("");
      setBaseUrl("");
      setSelectedProviderId(created.id);
      setBanner(`Provider "${created.name}" created (ID: ${created.id}).`);
      await loadCatalog();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create provider");
    } finally {
      setSavingProvider(false);
    }
  };

  const handleHealthCheck = async (providerId: string) => {
    setError(null);
    setBanner(null);
    setCheckingHealthId(providerId);

    try {
      const updated = await checkProviderHealth(providerId);
      setProviders((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setBanner(
        `Health check for ${updated.name}: ${updated.is_healthy ? "Healthy" : "Unhealthy"}`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Health check failed");
    } finally {
      setCheckingHealthId(null);
    }
  };

  const handleRegisterModel = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProviderId || !modelIdentifier.trim() || !displayName.trim() || savingModel) {
      return;
    }

    setError(null);
    setBanner(null);
    setSavingModel(true);

    try {
      const created = await registerModel({
        provider_id: selectedProviderId,
        model_identifier: modelIdentifier.trim(),
        display_name: displayName.trim(),
        input_cost_per_1k: inputCost || "0",
        output_cost_per_1k: outputCost || "0",
      });
      setBanner(`Model "${created.display_name}" (${created.model_identifier}) registered.`);
      await loadCatalog();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to register model");
    } finally {
      setSavingModel(false);
    }
  };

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
        <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">1. Add LLM Provider &amp; Key</h2>
            <p className="text-xs text-slate-500">
              Encrypts <code>api_key</code> via Fernet (<code>POST /api/v1/models/providers</code>).
            </p>
          </div>

          <form onSubmit={handleCreateProvider} className="flex flex-col gap-3">
            <select
              value={providerName}
              onChange={(e) => {
                const next = e.target.value;
                setProviderName(next);
                if (next === "openrouter" && !baseUrl) {
                  setBaseUrl("https://openrouter.ai/api/v1");
                }
              }}
              className="rounded border px-3 py-2 text-sm"
            >
              <option value="openai">openai</option>
              <option value="openrouter">openrouter</option>
              <option value="anthropic">anthropic</option>
              <option value="gemini">gemini</option>
              <option value="ollama">ollama</option>
              <option value="vllm">vllm</option>
            </select>

            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="API key (optional for local Ollama/vLLM)"
              autoComplete="off"
              className="rounded border px-3 py-2 font-mono text-sm"
            />

            <input
              type="url"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="Optional base URL (e.g., http://localhost:11434/v1)"
              className="rounded border px-3 py-2 text-sm"
            />

            <button
              type="submit"
              disabled={savingProvider}
              className="self-start rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {savingProvider ? "Saving..." : "Save Provider"}
            </button>
          </form>
        </section>

        <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">2. Register Model</h2>
            <p className="text-xs text-slate-500">
              Binds a model identifier to a provider (<code>POST /api/v1/models</code>).
            </p>
          </div>

          <form onSubmit={handleRegisterModel} className="flex flex-col gap-3">
            <select
              value={selectedProviderId}
              onChange={(e) => setSelectedProviderId(e.target.value)}
              className="rounded border px-3 py-2 text-sm"
              required
            >
              <option value="" disabled>
                Select provider...
              </option>
              {providers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.id.slice(0, 8)}...)
                </option>
              ))}
            </select>

            <input
              type="text"
              value={modelIdentifier}
              onChange={(e) => setModelIdentifier(e.target.value)}
              placeholder="Model identifier (e.g., gpt-4o, claude-3-5-sonnet-latest)"
              className="rounded border px-3 py-2 font-mono text-sm"
              required
            />

            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Display name"
              className="rounded border px-3 py-2 text-sm"
              required
            />

            <div className="grid grid-cols-2 gap-3">
              <input
                type="text"
                value={inputCost}
                onChange={(e) => setInputCost(e.target.value)}
                placeholder="Input $/1k"
                className="rounded border px-3 py-2 text-sm"
              />
              <input
                type="text"
                value={outputCost}
                onChange={(e) => setOutputCost(e.target.value)}
                placeholder="Output $/1k"
                className="rounded border px-3 py-2 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={!selectedProviderId || savingModel}
              className="self-start rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {savingModel ? "Registering..." : "Register Model"}
            </button>
          </form>
        </section>
      </div>

      <div className="flex flex-col gap-6 lg:col-span-7">
        <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-slate-900">Configured Providers</h2>
            <button
              type="button"
              onClick={() => void loadCatalog()}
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
                        className={`ml-1.5 rounded px-1.5 py-0.5 text-[11px] ${p.is_healthy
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
                    onClick={() => void handleHealthCheck(p.id)}
                    className="rounded border px-2.5 py-1 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    {checkingHealthId === p.id ? "Checking..." : "Health Check"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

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
      </div>
    </div>
  );
}