import { Badge, Field, Select } from "@/components/ui";
import type { ToolSpec } from "../api/types";

interface ToolSelectorCardProps {
  tools: ToolSpec[];
  selectedTool: ToolSpec | null;
  selectedName: string;
  onSelect: (name: string) => void;
}

export function ToolSelectorCard({
  tools,
  selectedTool,
  selectedName,
  onSelect,
}: ToolSelectorCardProps) {
  return (
    <div className="flex flex-col gap-3">
      <Field htmlFor="tool-sandbox-select" label="Select Tool">
        <Select
          id="tool-sandbox-select"
          value={selectedName}
          onChange={(e) => onSelect(e.target.value)}
        >
          {tools.map((t) => (
            <option key={t.name} value={t.name}>
              {t.name} {t.requires_approval ? "(approval required)" : ""}
            </option>
          ))}
        </Select>
      </Field>

      {selectedTool && (
        <div className="rounded-xl border border-slate-200/90 bg-slate-50/80 p-3.5 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-950/70 dark:text-slate-300">
          <p className="font-medium text-slate-900 dark:text-slate-100">
            {selectedTool.description}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
            <Badge tone={selectedTool.requires_approval ? "warning" : "neutral"}>
              {selectedTool.requires_approval ? "Approval required" : "Auto-approved"}
            </Badge>
            <Badge tone="neutral">Timeout: {selectedTool.timeout_seconds}s</Badge>
          </div>
        </div>
      )}
    </div>
  );
}