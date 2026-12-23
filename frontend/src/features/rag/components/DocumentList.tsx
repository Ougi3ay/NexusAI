import { Badge, Button, Card } from "@/components/ui";
import type { DocumentResponse } from "../api/types";

interface DocumentListProps {
  documents: DocumentResponse[];
  loading: boolean;
  deletingId: string | null;
  onRefresh: () => void;
  onDelete: (documentId: string) => void;
}

export function DocumentList({
  documents,
  loading,
  deletingId,
  onRefresh,
  onDelete,
}: DocumentListProps) {
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Indexed Documents
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {documents.length} in pgvector store
          </p>
        </div>
        <Button size="sm" variant="secondary" onClick={onRefresh} disabled={loading}>
          {loading ? "Refreshing..." : "Refresh"}
        </Button>
      </div>

      {loading ? (
        <div className="space-y-2">
          <div className="h-14 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800/70" />
          <div className="h-14 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800/70" />
        </div>
      ) : documents.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          No indexed documents yet.
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {documents.map((doc) => (
            <div
              key={doc.id}
              className="flex items-center justify-between gap-3 rounded-xl border border-slate-200/90 bg-slate-50/60 px-3.5 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-950/60"
            >
              <div className="min-w-0">
                <div className="truncate font-medium text-slate-900 dark:text-slate-100">
                  {doc.title}
                </div>
                <div className="mt-1 flex items-center gap-2 font-mono text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
                  <span>{doc.chunk_count} chunks</span>
                  <Badge tone={doc.status === "ready" || doc.status === "indexed" ? "success" : "neutral"}>
                    {doc.status}
                  </Badge>
                </div>
              </div>
              <Button
                size="sm"
                variant="danger"
                loading={deletingId === doc.id}
                onClick={() => onDelete(doc.id)}
                className="shrink-0"
              >
                {deletingId === doc.id ? "Deleting..." : "Delete"}
              </Button>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}