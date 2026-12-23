import type { Citation } from "../api/types";

interface CitationInspectorProps {
  citation: Citation;
}

export function CitationInspector({ citation }: CitationInspectorProps) {
  return (
    <div className="rounded-lg border border-indigo-200 bg-indigo-50/60 p-3 text-xs">
      <div className="font-semibold text-indigo-950">
        Source [{citation.citation_index}]: {citation.title} (chunk #{citation.chunk_index})
      </div>
      {citation.source_uri && (
        <div className="mt-0.5 font-mono text-[11px] text-indigo-800">
          {citation.source_uri}
        </div>
      )}
      <p className="mt-1 whitespace-pre-wrap text-slate-700">{citation.excerpt}</p>
    </div>
  );
}