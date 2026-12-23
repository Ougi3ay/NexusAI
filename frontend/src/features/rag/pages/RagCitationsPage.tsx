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

  return (
    <div className="mx-auto grid max-w-6xl gap-6 p-6 lg:grid-cols-12">
      {error && (
        <div className="rounded border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-700 lg:col-span-12">
          {error}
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