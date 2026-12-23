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
    <div className="flex flex-col gap-2">
      <div className="flex flex-col gap-1.5">
        <label className="text-xs font-semibold uppercase text-slate-500">Select Tool</label>
        <select
          value={selectedName}
          onChange={(e) => onSelect(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        >
          {tools.map((t) => (
            <option key={t.name} value={t.name}>
              {t.name} {t.requires_approval ? "(approval required)" : ""}
            </option>
          ))}
        </select>
      </div>

      {selectedTool && (
        <div className="rounded bg-slate-50 p-3 text-xs text-slate-700">
          <p className="font-medium text-slate-900">{selectedTool.description}</p>
          <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-slate-600">
            <span>Requires Approval: {selectedTool.requires_approval ? "Yes" : "No"}</span>
            <span>Timeout: {selectedTool.timeout_seconds}s</span>
          </div>
        </div>
      )}
    </div>
  );
}