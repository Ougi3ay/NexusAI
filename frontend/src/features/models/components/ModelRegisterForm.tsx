import { useEffect, useState, type FormEvent } from "react";
import type { ModelRegisterRequest, ProviderResponse } from "../api/types";

interface ModelRegisterFormProps {
  providers: ProviderResponse[];
  preferredProviderId?: string;
  saving: boolean;
  onSubmit: (payload: ModelRegisterRequest) => Promise<void>;
}

export function ModelRegisterForm({
  providers,
  preferredProviderId,
  saving,
  onSubmit,
}: ModelRegisterFormProps) {
  const [selectedProviderId, setSelectedProviderId] = useState<string>(
    preferredProviderId ?? providers[0]?.id ?? "",
  );
  const [modelIdentifier, setModelIdentifier] = useState<string>("gpt-4o");
  const [displayName, setDisplayName] = useState<string>("GPT-4o Primary");
  const [inputCost, setInputCost] = useState<string>("0.005");
  const [outputCost, setOutputCost] = useState<string>("0.015");

  useEffect(() => {
    if (preferredProviderId) {
      setSelectedProviderId(preferredProviderId);
      return;
    }
    if (!selectedProviderId && providers[0]?.id) {
      setSelectedProviderId(providers[0].id);
    }
  }, [preferredProviderId, providers, selectedProviderId]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedProviderId || !modelIdentifier.trim() || !displayName.trim() || saving) {
      return;
    }
    await onSubmit({
      provider_id: selectedProviderId,
      model_identifier: modelIdentifier.trim(),
      display_name: displayName.trim(),
      input_cost_per_1k: inputCost || "0",
      output_cost_per_1k: outputCost || "0",
    });
  };

  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">2. Register Model</h2>
        <p className="text-xs text-slate-500">
          Binds a model identifier to a provider (<code>POST /api/v1/models</code>).
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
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
          placeholder="Model identifier (e.g., nvidia/nemotron-3-ultra-550b-a55b:free)"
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
          disabled={!selectedProviderId || saving}
          className="self-start rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {saving ? "Registering..." : "Register Model"}
        </button>
      </form>
    </section>
  );
}