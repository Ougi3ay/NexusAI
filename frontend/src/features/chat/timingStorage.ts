import type { StreamTiming } from "./api/types";

const STORAGE_KEY = "nexusai.message_timings.v1";

export type TimingMap = Record<string, StreamTiming>;

export function loadTimingMap(): TimingMap {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as unknown;
    return parsed && typeof parsed === "object" ? (parsed as TimingMap) : {};
  } catch {
    return {};
  }
}

export function saveMessageTiming(messageId: string, timing: StreamTiming): TimingMap {
  const current = loadTimingMap();
  const next: TimingMap = {
    ...current,
    [messageId]: {
      ...current[messageId],
      ...timing,
    },
  };
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage quota errors in restricted browsers.
  }
  return next;
}

export function formatDurationMs(ms?: number | null): string | null {
  if (typeof ms !== "number" || !Number.isFinite(ms) || ms < 0) return null;
  return ms < 1000 ? `${Math.round(ms)}ms` : `${(ms / 1000).toFixed(1)}s`;
}