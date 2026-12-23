import { useState, type FormEvent } from "react";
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
              : "bg-indigo-100 text-indigo-800 hover:bg-indigo-200"
          }`}
          title={found ? `${found.title} (Chunk #${found.chunk_index})` : `Citation ${citationNumber}`}
        >
          [{citationNumber}]
        </button>
      );
    });
  };

  return (
    <section className="flex flex-col gap-4 rounded-lg border bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold">2. Hybrid RAG Query &amp; Citations</h2>
        <p className="text-xs text-slate-500">
          Click inline citation badges to inspect source snippets and hybrid similarity scores.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask a question grounded in your indexed documents..."
            className="flex-1 rounded border px-3 py-2 text-sm"
            required
          />
          <button
            type="submit"
            disabled={querying || !query.trim()}
            className="rounded bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {querying ? "Searching..." : "Ask"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-6 text-xs text-slate-600">
          <label className="flex items-center gap-2">
            <span>Mode:</span>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as RagSearchMode)}
              className="rounded border px-2 py-1"
            >
              <option value="hybrid">hybrid</option>
              <option value="vector">vector</option>
              <option value="keyword">keyword</option>
            </select>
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
            />
          </label>
          <label className="flex items-center gap-2">
            <span>Top K:</span>
            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
              className="w-16 rounded border px-2 py-1"
            />
          </label>
        </div>
      </form>

      {result && (
        <div className="flex flex-col gap-4 border-t pt-4">
          <div className="rounded-lg bg-slate-50 p-4 text-sm leading-relaxed whitespace-pre-wrap text-slate-900">
            {renderContextWithChips(result.context_text, result.citations)}
          </div>

          {selectedCitation && <CitationInspector citation={selectedCitation} />}

          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Citations ({result.citations.length})
            </h3>
            <div className="flex flex-col gap-2">
              {result.citations.map((c) => (
                <button
                  key={`${c.chunk_id}-${c.citation_index}`}
                  type="button"
                  onClick={() => onSelectCitation(c)}
                  className="rounded border p-3 text-left text-xs hover:border-slate-400"
                >
                  <div className="flex items-center justify-between font-medium text-slate-800">
                    <span>
                      [{c.citation_index}] {c.title} (chunk #{c.chunk_index})
                    </span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px]">
                      score: {c.score.toFixed(4)}
                    </span>
                  </div>
                  <p className="mt-1.5 line-clamp-3 text-slate-600">{c.excerpt}</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}