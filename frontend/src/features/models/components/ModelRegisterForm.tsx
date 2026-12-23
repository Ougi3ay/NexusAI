import { useEffect, useState, type FormEvent } from "react";
import { Button, Card, Field, Input, Select } from "@/components/ui";
import type {
  ModelCapabilities,
  ModelRegisterRequest,
  ProviderResponse,
} from "../api/types";

interface ModelRegisterFormProps {
  providers: ProviderResponse[];
  preferredProviderId?: string;
  saving: boolean;
  onSubmit: (payload: ModelRegisterRequest) => Promise<void>;
}

const QUICK_PRESETS = [
  {
    label: "Nemotron Free",
    identifier: "nvidia/nemotron-3-ultra-550b-a55b:free",
    displayName: "Nemotron 3 Ultra (Free)",
    inCost: "0",
    outCost: "0",
  },
  {
    label: "Flint v1.1 Free",
    identifier: "recursive/flint-v1.1:free",
    displayName: "Flint v1.1 Updated",
    inCost: "0",
    outCost: "0",
  },
  {
    label: "GPT-4o",
    identifier: "gpt-4o",
    displayName: "GPT-4o Primary",
    inCost: "0.005",
    outCost: "0.015",
  },
];

export function ModelRegisterForm({
  providers,
  preferredProviderId,
  saving,
  onSubmit,
}: ModelRegisterFormProps) {
  const [selectedProviderId, setSelectedProviderId] = useState<string>(
    preferredProviderId ?? providers[0]?.id ?? "",
  );
  const [modelIdentifier, setModelIdentifier] = useState<string>(
    "nvidia/nemotron-3-ultra-550b-a55b:free",
  );
  const [displayName, setDisplayName] = useState<string>("Nemotron 3 Ultra (Free)");
  const [inputCost, setInputCost] = useState<string>("0");
  const [outputCost, setOutputCost] = useState<string>("0");
  const [capabilities, setCapabilities] = useState<ModelCapabilities>({
    streaming: true,
    tool_calling: true,
    vision: false,
    json_mode: true,
  });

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
      capabilities,
      input_cost_per_1k: inputCost || "0",
      output_cost_per_1k: outputCost || "0",
    });
  };

  return (
    <Card className="flex flex-col gap-3.5">
      <div>
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-900 text-[11px] font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
            2
          </span>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Register Model
          </h2>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Bind a model identifier and pricing to a configured provider.
        </p>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {QUICK_PRESETS.map((preset) => (
          <Button
            key={preset.identifier}
            size="sm"
            variant="secondary"
            onClick={() => {
              setModelIdentifier(preset.identifier);
              setDisplayName(preset.displayName);
              setInputCost(preset.inCost);
              setOutputCost(preset.outCost);
            }}
          >
            {preset.label}
          </Button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <Select
          value={selectedProviderId}
          onChange={(e) => setSelectedProviderId(e.target.value)}
          required
        >
          <option value="" disabled>
            Select provider...
          </option>
          {providers.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.id.slice(0, 8)})
            </option>
          ))}
        </Select>

        <Input
          type="text"
          value={modelIdentifier}
          onChange={(e) => setModelIdentifier(e.target.value)}
          placeholder="Model identifier (e.g., nvidia/nemotron-3-ultra-550b-a55b:free)"
          className="font-mono"
          required
        />

        <Input
          type="text"
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
          placeholder="Display name"
          required
        />

        <div className="grid grid-cols-2 gap-2.5">
          <Field label="Input $/1k">
            <Input
              type="text"
              value={inputCost}
              onChange={(e) => setInputCost(e.target.value)}
              className="tabular-nums"
            />
          </Field>
          <Field label="Output $/1k">
            <Input
              type="text"
              value={outputCost}
              onChange={(e) => setOutputCost(e.target.value)}
              className="tabular-nums"
            />
          </Field>
        </div>

        <div className="flex flex-wrap gap-2 pt-0.5">
          {(
            [
              ["streaming", "Streaming"],
              ["tool_calling", "Tools"],
              ["vision", "Vision"],
              ["json_mode", "JSON"],
            ] as const
          ).map(([key, label]) => {
            const active = Boolean(capabilities[key]);
            return (
              <Button
                key={key}
                size="sm"
                variant={active ? "secondary" : "ghost"}
                onClick={() => setCapabilities((prev) => ({ ...prev, [key]: !active }))}
                className={
                  active
                    ? "border-indigo-500/50 bg-indigo-50 text-indigo-700 hover:bg-indigo-100/70 dark:border-indigo-400/50 dark:bg-indigo-950/70 dark:text-indigo-200 dark:hover:bg-indigo-950"
                    : "border border-slate-200 dark:border-slate-700"
                }
              >
                {label}
              </Button>
            );
          })}
        </div>

        <Button
          type="submit"
          variant="primary"
          loading={saving}
          disabled={!selectedProviderId || saving}
          className="mt-1 self-start bg-indigo-600 text-white hover:bg-indigo-500 dark:bg-indigo-600 dark:text-white dark:hover:bg-indigo-500"
        >
          {saving ? "Registering..." : "Register Model"}
        </Button>
      </form>
    </Card>
  );
}