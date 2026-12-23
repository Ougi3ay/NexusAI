import { useState, type FormEvent } from "react";
import { Button, Card, Field, Input } from "@/components/ui";
import type { IngestDocumentRequest } from "../api/types";

interface IngestFormProps {
  ingesting: boolean;
  banner: string | null;
  onSubmit: (payload: IngestDocumentRequest) => Promise<boolean>;
}

const TEXTAREA_CLASS =
  "w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 placeholder:text-slate-400 transition focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/10 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-slate-500 dark:focus:ring-slate-100/10";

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
    <Card className="flex flex-col gap-3.5">
      <div>
        <div className="flex items-center gap-2">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-900 text-[11px] font-semibold text-white dark:bg-slate-100 dark:text-slate-900">
            1
          </span>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Ingest Knowledge Document
          </h2>
        </div>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Chunks text, generates embeddings, and indexes vectors + tsvector in PostgreSQL.
        </p>
      </div>

      {banner && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-200">
          {banner}
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <Field htmlFor="rag-doc-title" label="Title">
          <Input
            id="rag-doc-title"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title (e.g., Security Policy v2)"
            required
          />
        </Field>

        <Field htmlFor="rag-source-uri" label="Source URI" hint="Optional">
          <Input
            id="rag-source-uri"
            type="text"
            value={sourceUri}
            onChange={(e) => setSourceUri(e.target.value)}
            placeholder="e.g., docs/security.md"
          />
        </Field>

        <Field htmlFor="rag-content" label="Content">
          <textarea
            id="rag-content"
            rows={7}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Paste document content to chunk and embed..."
            className={TEXTAREA_CLASS}
            required
          />
        </Field>

        <Button
          type="submit"
          variant="primary"
          loading={ingesting}
          disabled={ingesting || !title.trim() || !content.trim()}
          className="mt-1 self-start"
        >
          {ingesting ? "Ingesting..." : "Ingest & Embed"}
        </Button>
      </form>
    </Card>
  );
}