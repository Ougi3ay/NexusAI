import { useEffect, useRef } from "react";
import { Button, useToast } from "@/components/ui";
import { CitationInspector } from "../components/CitationInspector";
import { DocumentList } from "../components/DocumentList";
import { IngestForm } from "../components/IngestForm";
import { RagQueryPanel } from "../components/RagQueryPanel";
import { useRagWorkspace } from "../hooks/useRagWorkspace";

export function RagCitationsWorkspace() {
  const {
    documents,
    loadingDocs,
    ingesting,
    deletingId,
    ingestBanner,
    querying,
    ragResult,
    selectedCitation,
    setSelectedCitation,
    error,
    refreshDocuments,
    handleIngest,
    handleDeleteDocument,
    handleQuery,
  } = useRagWorkspace();

  const { toast } = useToast();
  const lastErrorRef = useRef<string | null>(null);

  useEffect(() => {
    if (!error) {
      lastErrorRef.current = null;
      return;
    }
    if (lastErrorRef.current !== error) {
      lastErrorRef.current = error;
      toast({
        tone: "danger",
        title: "RAG request failed",
        description: error,
        actionLabel: "Retry",
        onAction: () => {
          void refreshDocuments();
        },
      });
    }
  }, [error, refreshDocuments, toast]);

  return (
    <div className="mx-auto grid max-w-6xl gap-6 p-6 lg:grid-cols-12">
      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/50 dark:text-rose-200 lg:col-span-12">
          <span className="min-w-0 truncate">{error}</span>
          <Button size="sm" variant="danger" onClick={() => void refreshDocuments()}>
            Retry
          </Button>
        </div>
      )}

      <div className="flex flex-col gap-6 lg:col-span-5">
        <IngestForm ingesting={ingesting} banner={ingestBanner} onSubmit={handleIngest} />
        <DocumentList
          documents={documents}
          loading={loadingDocs}
          deletingId={deletingId}
          onRefresh={() => void refreshDocuments()}
          onDelete={(id) => void handleDeleteDocument(id)}
        />
      </div>

      <div className="flex flex-col gap-4 lg:col-span-7">
        <RagQueryPanel
          querying={querying}
          result={ragResult}
          selectedCitation={selectedCitation}
          onSelectCitation={setSelectedCitation}
          onQuery={handleQuery}
        />
        {selectedCitation && !ragResult && <CitationInspector citation={selectedCitation} />}
      </div>
    </div>
  );
}