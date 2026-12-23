import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/libs/api/client";
import {
  deleteDocument,
  ingestDocument,
  listDocuments,
  queryRagWithCitations,
} from "../api/client";
import type {
  Citation,
  DocumentResponse,
  IngestDocumentRequest,
  RagQueryRequest,
  RagQueryResponse,
} from "../api/types";

export function useRagWorkspace() {
  const [documents, setDocuments] = useState<DocumentResponse[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [ingesting, setIngesting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [ingestBanner, setIngestBanner] = useState<string | null>(null);

  const [querying, setQuerying] = useState(false);
  const [ragResult, setRagResult] = useState<RagQueryResponse | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const refreshDocuments = useCallback(async () => {
    setLoadingDocs(true);
    try {
      const items = await listDocuments();
      if (!mountedRef.current) return;
      setDocuments(items);
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err instanceof ApiError ? err.message : "Failed to load documents");
    } finally {
      if (mountedRef.current) {
        setLoadingDocs(false);
      }
    }
  }, []);

  useEffect(() => {
    void refreshDocuments();
  }, [refreshDocuments]);

  const handleIngest = useCallback(
    async (payload: IngestDocumentRequest) => {
      if (ingesting) return false;
      setError(null);
      setIngestBanner(null);
      setIngesting(true);
      try {
        const doc = await ingestDocument(payload);
        if (!mountedRef.current) return true;
        setDocuments((prev) => [doc, ...prev]);
        setIngestBanner(
          `Ingested "${doc.title}" (${doc.chunk_count} chunks, ID: ${doc.id})`,
        );
        return true;
      } catch (err) {
        if (!mountedRef.current) return false;
        setError(err instanceof ApiError ? err.message : "Document ingestion failed");
        return false;
      } finally {
        if (mountedRef.current) {
          setIngesting(false);
        }
      }
    },
    [ingesting],
  );

  const handleDeleteDocument = useCallback(async (documentId: string) => {
    setError(null);
    setDeletingId(documentId);
    try {
      await deleteDocument(documentId);
      if (!mountedRef.current) return;
      setDocuments((prev) => prev.filter((d) => d.id !== documentId));
      setSelectedCitation((prev) => (prev?.document_id === documentId ? null : prev));
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err instanceof ApiError ? err.message : "Failed to delete document");
    } finally {
      if (mountedRef.current) {
        setDeletingId(null);
      }
    }
  }, []);

  const handleQuery = useCallback(
    async (payload: RagQueryRequest) => {
      if (querying) return;
      setError(null);
      setSelectedCitation(null);
      setQuerying(true);
      try {
        const res = await queryRagWithCitations(payload);
        if (!mountedRef.current) return;
        setRagResult(res);
        if (res.citations.length > 0) {
          setSelectedCitation(res.citations[0]);
        }
      } catch (err) {
        if (!mountedRef.current) return;
        setError(err instanceof ApiError ? err.message : "RAG query failed");
      } finally {
        if (mountedRef.current) {
          setQuerying(false);
        }
      }
    },
    [querying],
  );

  return {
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
  };
}