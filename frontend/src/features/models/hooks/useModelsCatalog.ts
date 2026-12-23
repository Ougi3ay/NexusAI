import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/libs/api/client";
import {
  checkProviderHealth,
  createProvider,
  listModels,
  listProviders,
  registerModel,
} from "../api/client";
import type {
  ModelRegisterRequest,
  ModelResponse,
  ProviderCreateRequest,
  ProviderResponse,
} from "../api/types";

export function useModelsCatalog() {
  const [providers, setProviders] = useState<ProviderResponse[]>([]);
  const [models, setModels] = useState<ModelResponse[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [savingProvider, setSavingProvider] = useState<boolean>(false);
  const [savingModel, setSavingModel] = useState<boolean>(false);
  const [checkingHealthId, setCheckingHealthId] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [providerList, modelList] = await Promise.all([listProviders(), listModels()]);
      if (!mountedRef.current) return;
      setProviders(providerList);
      setModels(modelList);
      return { providers: providerList, models: modelList };
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err instanceof ApiError ? err.message : "Failed to load providers and models");
      return undefined;
    } finally {
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const addProvider = useCallback(
    async (payload: ProviderCreateRequest) => {
      if (savingProvider) return null;
      setError(null);
      setBanner(null);
      setSavingProvider(true);
      try {
        const created = await createProvider(payload);
        if (!mountedRef.current) return created;
        setBanner(`Provider "${created.name}" created (ID: ${created.id}).`);
        await loadCatalog();
        return created;
      } catch (err) {
        if (mountedRef.current) {
          setError(err instanceof ApiError ? err.message : "Failed to create provider");
        }
        return null;
      } finally {
        if (mountedRef.current) {
          setSavingProvider(false);
        }
      }
    },
    [loadCatalog, savingProvider],
  );

  const runHealthCheck = useCallback(async (providerId: string) => {
    setError(null);
    setBanner(null);
    setCheckingHealthId(providerId);
    try {
      const updated = await checkProviderHealth(providerId);
      if (!mountedRef.current) return updated;
      setProviders((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setBanner(
        `Health check for ${updated.name}: ${updated.is_healthy ? "Healthy" : "Unhealthy"}`,
      );
      return updated;
    } catch (err) {
      if (mountedRef.current) {
        setError(err instanceof ApiError ? err.message : "Health check failed");
      }
      return null;
    } finally {
      if (mountedRef.current) {
        setCheckingHealthId(null);
      }
    }
  }, []);

  const addModel = useCallback(
    async (payload: ModelRegisterRequest) => {
      if (savingModel) return null;
      setError(null);
      setBanner(null);
      setSavingModel(true);
      try {
        const created = await registerModel(payload);
        if (!mountedRef.current) return created;
        setBanner(`Model "${created.display_name}" (${created.model_identifier}) registered.`);
        await loadCatalog();
        return created;
      } catch (err) {
        if (mountedRef.current) {
          setError(err instanceof ApiError ? err.message : "Failed to register model");
        }
        return null;
      } finally {
        if (mountedRef.current) {
          setSavingModel(false);
        }
      }
    },
    [loadCatalog, savingModel],
  );

  return {
    providers,
    models,
    loading,
    savingProvider,
    savingModel,
    checkingHealthId,
    banner,
    error,
    loadCatalog,
    addProvider,
    runHealthCheck,
    addModel,
  };
}