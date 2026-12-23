import { useState, type FormEvent } from "react";
import { Button, Card, Field, Input, PasswordInput, Select } from "@/components/ui";
import type { ProviderCreateRequest, ProviderType } from "../api/types";

interface ProviderFormProps {
  saving: boolean;
  onSubmit: (payload: ProviderCreateRequest) => Promise<void>;
}

const PROVIDER_OPTIONS: Array<{ value: ProviderType; label: string; defaultUrl?: string }> = [
  { value: "openai", label: "OpenAI" },
  { value: "openrouter", label: "OpenRouter", defaultUrl: "https://openrouter.ai/api/v1" },
  { value: "anthropic", label: "Anthropic" },
  { value: "gemini", label: "Gemini" },
  { value: "ollama", label: "Ollama (Local)", defaultUrl: "http://localhost:11434/v1" },
  { value: "huggingface", label: "HuggingFace" },
];

export function ProviderForm({ saving, onSubmit }: ProviderFormProps) {
  const [providerName, setProviderName] = useState<ProviderType>("openrouter");
  const [apiKey, setApiKey] = useState<string>("");
  const [baseUrl, setBaseUrl] = useState<string>("https://openrouter.ai/api/v1");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (saving) return;
    await onSubmit({
      name: providerName,
      api_key: apiKey.trim() || null,
      base_url: baseUrl.trim() || null,
    });
    setApiKey("");
  };

  return (
    <Card className="flex flex-col gap-3.5">
      <div>
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-900 text-[11px] font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
            1
          </span>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Add LLM Provider &amp; Key
          </h2>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Encrypts{" "}
          <code className="rounded bg-slate-100 px-1 py-0.5 dark:bg-slate-800">api_key</code> via
          Fernet.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <Field htmlFor="provider-name" label="Provider">
          <Select
            id="provider-name"
            value={providerName}
            onChange={(e) => {
              const next = e.target.value as ProviderType;
              setProviderName(next);
              const meta = PROVIDER_OPTIONS.find((o) => o.value === next);
              if (meta?.defaultUrl) {
                setBaseUrl(meta.defaultUrl);
              }
            }}
          >
            {PROVIDER_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
        </Field>

        <Field htmlFor="provider-api-key" label="API Key">
          <PasswordInput
            id="provider-api-key"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="Optional for local Ollama"
            autoComplete="off"
          />
        </Field>

        <Field htmlFor="provider-base-url" label="Base URL">
          <Input
            id="provider-base-url"
            type="url"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="https://openrouter.ai/api/v1"
          />
        </Field>

        <Button type="submit" variant="primary" loading={saving} className="mt-1 self-start">
          {saving ? "Saving..." : "Save Provider"}
        </Button>
      </form>
    </Card>
  );
}