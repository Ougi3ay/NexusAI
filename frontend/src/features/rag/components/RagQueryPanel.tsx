import { useState, type FormEvent } from "react";
import { Badge, Button, Card, Input, Select } from "@/components/ui";
import type { Citation, RagQueryRequest, RagQueryResponse, RagSearchMode } from "../api/types";
import { CitationInspector } from "./CitationInspector";

interface RagQueryPanelProps {
  querying: boolean;
  result: RagQueryResponse | null;
  selectedCitation: Citation | null;
  onSelectCitation: (citation: Citation) => void;
  onQuery: (payload: RagQueryRequest) => Promise<void>;
}

export function RagQueryPanel({
  querying,
  result,
  selectedCitation,
  onSelectCitation,
  onQuery,
}: RagQueryPanelProps) {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<RagSearchMode>("hybrid");
  const [vectorWeight, setVectorWeight] = useState(0.7);
  const [topK, setTopK] = useState(5);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!query.trim() || querying) return;
    await onQuery({
      query: query.trim(),
      mode,
      top_k: Math.min(20, Math.max(1, topK)),
      vector_weight: vectorWeight,
    });
  };

  const renderContextWithChips = (contextText: string, citations: Citation[]) => {
    const parts = contextText.split(/(\[\d+\])/g);
    return parts.map((part, idx) => {
      const match = /^\[(\d+)\]$/.exec(part);
      if (!match) {
        return <span key={idx}>{part}</span>;
      }
      const citationNumber = Number(match[1]);
      const found = citations.find((c) => c.citation_index === citationNumber);
      const isSelected = selectedCitation?.citation_index === citationNumber;

      return (
        <button
          key={idx}
          type="button"
          onClick={() => found && onSelectCitation(found)}
          className={`mx-0.5 inline-flex items-center rounded px-1.5 py-0.5 text-xs font-semibold transition ${
            isSelected
              ? "bg-indigo-600 text-white"
              : "bg-indigo-100 text-indigo-800 hover:bg-indigo-200 dark:bg-indigo-950/80 dark:text-indigo-200 dark:hover:bg-indigo-900"
          }`}
          title={found ? `${found.title} (Chunk #${found.chunk_index})` : `Citation ${citationNumber}`}
        >
          [{citationNumber}]
        </button>
      );
    });
  };

  return (
    <Card className="flex flex-col gap-4">
      <div>
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-600 text-[11px] font-semibold text-white">
            2
          </span>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Hybrid RAG Query &amp; Citations
          </h2>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Click inline citation badges to inspect source snippets and hybrid similarity scores.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex gap-2">
          <Input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a question grounded in your indexed documents..."
            className="flex-1"
            required
          />
          <Button
            type="submit"
            variant="primary"
            loading={querying}
            disabled={querying || !query.trim()}
            className="shrink-0 bg-indigo-600 text-white hover:bg-indigo-500 dark:bg-indigo-600 dark:text-white dark:hover:bg-indigo-500"
          >
            {querying ? "Searching..." : "Ask"}
          </Button>
        </div>

        <div className="flex flex-wrap items-center gap-5 text-xs text-slate-600 tabular-nums dark:text-slate-300">
          <label className="flex items-center gap-2">
            <span>Mode</span>
            <Select
              value={mode}
              onChange={(e) => setMode(e.target.value as RagSearchMode)}
              className="w-auto rounded-lg px-2.5 py-1 text-xs"
            >
              <option value="hybrid">hybrid</option>
              <option value="vector">vector</option>
              <option value="keyword">keyword</option>
            </Select>
          </label>
          <label className="flex items-center gap-2">
            <span>Vector Weight: {vectorWeight.toFixed(2)}</span>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={vectorWeight}
              onChange={(e) => setVectorWeight(Number(e.target.value))}
              className="accent-indigo-600"
            />
          </label>
          <label className="flex items-center gap-2">
            <span>Top K</span>
            <Input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="w-16 px-2 py-1 text-xs"
            />
          </label>
        </div>
      </form>

      {result && (
        <div className="flex flex-col gap-4 border-t border-slate-200 pt-4 dark:border-slate-800">
          <div className="rounded-xl border border-slate-200/80 bg-slate-50 p-4 text-sm leading-relaxed whitespace-pre-wrap text-slate-900 dark:border-slate-800 dark:bg-slate-950/70 dark:text-slate-100">
            {renderContextWithChips(result.context_text, result.citations)}
          </div>

          {selectedCitation && <CitationInspector citation={selectedCitation} />}

          <div>
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Citations ({result.citations.length})
            </h3>
            <div className="flex flex-col gap-2">
              {result.citations.map((c) => {
                const isSelected = selectedCitation?.chunk_id === c.chunk_id &&
                  selectedCitation?.citation_index === c.citation_index;
                return (
                  <button
                    key={`${c.chunk_id}-${c.citation_index}`}
                    type="button"
                    onClick={() => onSelectCitation(c)}
                    className={`rounded-xl border p-3 text-left text-xs transition ${
                      isSelected
                        ? "border-indigo-500 bg-indigo-50/50 dark:border-indigo-500/70 dark:bg-indigo-950/40"
                        : "border-slate-200/90 bg-slate-50/60 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-950/60 dark:hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 font-medium text-slate-800 dark:text-slate-100">
                      <span className="truncate">
                        [{c.citation_index}] {c.title} (chunk #{c.chunk_index})
                      </span>
                      <Badge tone="neutral" className="shrink-0 font-mono text-[10px]">
                        score: {c.score.toFixed(4)}
                      </Badge>
                    </div>
                    <p className="mt-1.5 line-clamp-3 text-slate-600 dark:text-slate-400">
                      {c.excerpt}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}