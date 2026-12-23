import { useState, type FormEvent } from "react";
import type { ProviderCreateRequest, ProviderType } from "../api/types";

interface ProviderFormProps {
  saving: boolean;
  onSubmit: (payload: ProviderCreateRequest) => Promise<void>;
}

const PROVIDER_OPTIONS: ProviderType[] = [
  "openai",
  "openrouter",
  "anthropic",
  "gemini",
  "ollama",
  "huggingface",
];

export function ProviderForm({ saving, onSubmit }: ProviderFormProps) {
  const [providerName, setProviderName] = useState<ProviderType>("openai");
  const [apiKey, setApiKey] = useState<string>("");
  const [baseUrl, setBaseUrl] = useState<string>("");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (saving) return;
    await onSubmit({
      name: providerName,
      api_key: apiKey.trim() || null,
      base_url: baseUrl.trim() || null,
    });
    setApiKey("");
    setBaseUrl("");
  };

  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">1. Add LLM Provider &amp; Key</h2>
        <p className="text-xs text-slate-500">
          Encrypts <code>api_key</code> via Fernet (<code>POST /api/v1/models/providers</code>).
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <select
          value={providerName}
          onChange={(e) => {
            const next = e.target.value as ProviderType;
            setProviderName(next);
            if (next === "openrouter" && !baseUrl) {
              setBaseUrl("https://openrouter.ai/api/v1");
            }
          }}
          className="rounded border px-3 py-2 text-sm"
        >
          {PROVIDER_OPTIONS.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </select>

        <input
          type="password"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          placeholder="API key (optional for local Ollama)"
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
          disabled={saving}
          className="self-start rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {saving ? "Saving..." : "Save Provider"}
        </button>
      </form>
    </section>
  );
}