import { Badge, Card } from "@/components/ui";
import type { Citation } from "../api/types";

interface CitationInspectorProps {
  citation: Citation;
}

export function CitationInspector({ citation }: CitationInspectorProps) {
  return (
    <Card className="border-indigo-200/90 bg-indigo-50/60 p-4 shadow-none dark:border-indigo-900/70 dark:bg-indigo-950/35">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-semibold text-indigo-950 dark:text-indigo-200">
          Source [{citation.citation_index}]: {citation.title}
        </div>
        <Badge tone="accent" className="font-mono text-[10px]">
          chunk #{citation.chunk_index}
        </Badge>
      </div>
      {citation.source_uri && (
        <div className="mt-1 truncate font-mono text-[11px] text-indigo-800 dark:text-indigo-300">
          {citation.source_uri}
        </div>
      )}
      <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-700 dark:text-slate-300">
        {citation.excerpt}
      </p>
    </Card>
  );
}