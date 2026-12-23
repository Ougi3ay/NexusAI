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
    <section className="flex flex-col gap-3 rounded-lg border bg-white p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-900">Indexed Documents</h2>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded border px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>
      {loading ? (
        <p className="text-xs text-slate-500">Loading documents...</p>
      ) : documents.length === 0 ? (
        <p className="text-xs text-slate-500">No indexed documents yet.</p>
      ) : (
        <div className="flex flex-col gap-2">
          {documents.map((doc) => (
            <div
              key={doc.id}
              className="flex items-center justify-between gap-2 rounded border px-3 py-2 text-xs"
            >
              <div className="min-w-0">
                <div className="truncate font-medium text-slate-900">{doc.title}</div>
                <div className="font-mono text-[11px] text-slate-500">
                  {doc.chunk_count} chunks • {doc.status}
                </div>
              </div>
              <button
                type="button"
                disabled={deletingId === doc.id}
                onClick={() => onDelete(doc.id)}
                className="rounded border border-red-200 px-2 py-1 text-red-700 hover:bg-red-50 disabled:opacity-50"
              >
                {deletingId === doc.id ? "Deleting..." : "Delete"}
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}