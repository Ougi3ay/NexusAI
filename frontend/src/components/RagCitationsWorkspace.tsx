import { useState, type FormEvent } from "react";
import { ApiError } from "../api/client";
import {
  ingestDocument,
  queryRagWithCitations,
  type Citation,
  type RAGQueryResponse,
} from "../api/rag";

export function RagCitationsWorkspace() {
  const [title, setTitle] = useState("");
  const [sourceUri, setSourceUri] = useState("");
  const [content, setContent] = useState("");
  const [ingesting, setIngesting] = useState(false);
  const [ingestBanner, setIngestBanner] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [vectorWeight, setVectorWeight] = useState(0.7);
  const [topK, setTopK] = useState(5);
  const [querying, setQuerying] = useState(false);
  const [ragResult, setRagResult] = useState<RAGQueryResponse | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleIngest = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim() || ingesting) return;

    setError(null);
    setIngestBanner(null);
    setIngesting(true);

    try {
      const res = await ingestDocument({
        title: title.trim(),
        content: content.trim(),
        source_uri: sourceUri.trim() || null,
      });
      setIngestBanner(
        `Ingested "${res.title}" (${res.chunks_created} chunks, ID: ${res.document_id})`,
      );
      setTitle("");
      setSourceUri("");
      setContent("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Document ingestion failed");
    } finally {
      setIngesting(false);
    }
  };

  const handleQuery = async (e: FormEvent) => {
    e.preventDefault();
    if (!query.trim() || querying) return;

    setError(null);
    setSelectedCitation(null);
    setQuerying(true);

    try {
      const res = await queryRagWithCitations({
        query: query.trim(),
        top_k: topK,
        vector_weight: vectorWeight,
      });
      setRagResult(res);
      if (res.citations.length > 0) {
        setSelectedCitation(res.citations[0]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "RAG query failed");
    } finally {
      setQuerying(false);
    }
  };

  const renderAnswerWithCitationChips = (answer: string, citations: Citation[]) => {
    const parts = answer.split(/(\[\d+\])/g);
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
          onClick={() => found && setSelectedCitation(found)}
          className={`mx-0.5 inline-flex items-center rounded px-1.5 py-0.5 text-xs font-semibold transition ${
            isSelected
              ? "bg-indigo-600 text-white"
              : "bg-indigo-100 text-indigo-800 hover:bg-indigo-200"
          }`}
          title={found ? `${found.document_title} (Chunk)` : `Citation ${citationNumber}`}
        >
          [{citationNumber}]
        </button>
      );
    });
  };

  return (
    <div className="mx-auto grid max-w-6xl gap-6 p-6 lg:grid-cols-12">
      {error && (
        <div className="rounded border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 lg:col-span-12">
          {error}
        </div>
      )}

      {/* Left Column: Knowledge Ingestion */}
      <section className="flex flex-col gap-3 rounded-lg border bg-white p-5 lg:col-span-5">
        <h2 className="text-lg font-semibold">1. Ingest Knowledge Document</h2>
        <p className="text-xs text-slate-500">
          Chunks text, generates embeddings, and indexes vectors + tsvector in PostgreSQL.
        </p>

        {ingestBanner && (
          <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            {ingestBanner}
          </div>
        )}

        <form onSubmit={handleIngest} className="flex flex-col gap-3">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title (e.g., Security Policy v2)"
            className="rounded border px-3 py-2 text-sm"
            required
          />
          <input
            type="text"
            value={sourceUri}
            onChange={(e) => setSourceUri(e.target.value)}
            placeholder="Optional source URI (e.g., docs/security.md)"
            className="rounded border px-3 py-2 text-sm"
          />
          <textarea
            rows={7}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Paste document content to chunk and embed..."
            className="rounded border p-3 text-sm"
            required
          />
          <button
            type="submit"
            disabled={ingesting || !title.trim() || !content.trim()}
            className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {ingesting ? "Ingesting..." : "Ingest & Embed"}
          </button>
        </form>
      </section>

      {/* Right Column: Hybrid Search & Grounded Citations */}
      <section className="flex flex-col gap-4 rounded-lg border bg-white p-5 lg:col-span-7">
        <div>
          <h2 className="text-lg font-semibold">2. Hybrid RAG Query &amp; Citations</h2>
          <p className="text-xs text-slate-500">
            Click inline citation badges to inspect source snippets and hybrid similarity scores.
          </p>
        </div>

        <form onSubmit={handleQuery} className="flex flex-col gap-3">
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
                max={25}
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                className="w-16 rounded border px-2 py-1"
              />
            </label>
          </div>
        </form>

        {ragResult && (
          <div className="flex flex-col gap-4 border-t pt-4">
            <div className="rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-900">
              {renderAnswerWithCitationChips(ragResult.answer, ragResult.citations)}
            </div>

            {selectedCitation && (
              <div className="rounded-lg border border-indigo-200 bg-indigo-50/60 p-3 text-xs">
                <div className="font-semibold text-indigo-950">
                  Source [{selectedCitation.citation_index}]: {selectedCitation.document_title}
                </div>
                <p className="mt-1 whitespace-pre-wrap text-slate-700">
                  {selectedCitation.snippet}
                </p>
              </div>
            )}

            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Retrieved Chunks ({ragResult.retrieved_chunks.length})
              </h3>
              <div className="flex flex-col gap-2">
                {ragResult.retrieved_chunks.map((chunk, idx) => (
                  <div
                    key={chunk.chunk_id}
                    className="rounded border p-3 text-xs hover:border-slate-400"
                  >
                    <div className="flex items-center justify-between font-medium text-slate-800">
                      <span>
                        [{idx + 1}] {chunk.document_title} (chunk #{chunk.chunk_index})
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px]">
                        score: {chunk.score.toFixed(4)}
                      </span>
                    </div>
                    <p className="mt-1.5 line-clamp-3 text-slate-600">{chunk.content}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}