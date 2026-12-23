import { useEffect, useState } from "react";
import { apiRequest } from "@/libs/api/client";

export interface ChatModelOption {
  id: string;
  label: string;
  identifier: string | null;
  isDefault: boolean;
}

interface RawModelRecord {
  id?: string;
  name?: string;
  label?: string;
  model_identifier?: string | null;
  identifier?: string | null;
  provider_model_id?: string | null;
  is_default?: boolean;
}

function normalizeModels(raw: unknown): ChatModelOption[] {
  const list = Array.isArray(raw)
    ? raw
    : raw && typeof raw === "object" && Array.isArray((raw as { items?: unknown }).items)
      ? (raw as { items: unknown[] }).items
      : raw && typeof raw === "object" && Array.isArray((raw as { models?: unknown }).models)
        ? (raw as { models: unknown[] }).models
        : [];

  return list
    .filter((item): item is RawModelRecord => Boolean(item && typeof item === "object"))
    .map((item) => {
      const id = String(item.id ?? "");
      const identifier =
        item.model_identifier ?? item.identifier ?? item.provider_model_id ?? null;
      const label = item.label ?? item.name ?? identifier ?? id;
      return {
        id,
        label,
        identifier,
        isDefault: Boolean(item.is_default),
      };
    })
    .filter((m) => m.id.length > 0);
}

export function useChatModels() {
  const [models, setModels] = useState<ChatModelOption[]>([]);
  const [loadingModels, setLoadingModels] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await apiRequest<unknown>("/api/v1/models");
        if (!active) return;
        setModels(normalizeModels(res));
      } catch {
        if (!active) return;
        setModels([]);
      } finally {
        if (active) setLoadingModels(false);
      }
    })();

    return () => {
      active = false;
    };
  }, []);

  return { models, loadingModels };
}