import { useState, type FormEvent } from "react";
import type { IngestDocumentRequest } from "../api/types";

interface IngestFormProps {
  ingesting: boolean;
  banner: string | null;
  onSubmit: (payload: IngestDocumentRequest) => Promise<boolean>;
}

export function IngestForm({ ingesting, banner, onSubmit }: IngestFormProps) {
  const [title, setTitle] = useState("");
  const [sourceUri, setSourceUri] = useState("");
  const [content, setContent] = useState("");

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim() || ingesting) return;

    const ok = await onSubmit({
      title: title.trim(),
      content: content.trim(),
      source_uri: sourceUri.trim() || null,
    });
    if (ok) {
      setTitle("");
      setSourceUri("");
      setContent("");
    }
  };

  return (
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <h2 className="text-lg font-semibold">1. Ingest Knowledge Document</h2>
      <p className="text-xs text-slate-500">
        Chunks text, generates embeddings, and indexes vectors + tsvector in PostgreSQL.
      </p>

      {banner && (
        <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          {banner}
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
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
  );
}