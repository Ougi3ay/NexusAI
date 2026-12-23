import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { Badge } from "./Badge";
import { cn } from "./cn";

export type ToastTone = "neutral" | "success" | "warning" | "danger" | "accent";

export interface ToastOptions {
  title: string;
  description?: string;
  tone?: ToastTone;
  durationMs?: number;
  actionLabel?: string;
  onAction?: () => void;
}

interface ToastItem extends ToastOptions {
  id: string;
}

interface ToastContextValue {
  toast: (options: ToastOptions) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const TONE_BORDER: Record<ToastTone, string> = {
  neutral: "border-slate-200 dark:border-slate-700",
  success: "border-emerald-300/90 dark:border-emerald-800/80",
  warning: "border-amber-300/90 dark:border-amber-800/80",
  danger: "border-rose-300/90 dark:border-rose-800/80",
  accent: "border-indigo-300/90 dark:border-indigo-800/80",
};

const TONE_LABEL: Record<ToastTone, string> = {
  neutral: "Notice",
  success: "Saved",
  warning: "Warning",
  danger: "Error",
  accent: "Info",
};

type TimerId = ReturnType<typeof setTimeout>;
const toastTimers = new Map<string, TimerId>();

function clearToastTimer(id: string): void {
  const timer = toastTimers.get(id);
  if (timer !== undefined) {
    clearTimeout(timer);
    toastTimers.delete(id);
  }
}

export function ToastProvider({
  children,
  maxToasts = 4,
}: {
  children: ReactNode;
  maxToasts?: number;
}) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    clearToastTimer(id);
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clear = useCallback(() => {
    for (const timer of toastTimers.values()) {
      clearTimeout(timer);
    }
    toastTimers.clear();
    setToasts([]);
  }, []);

  const toast = useCallback(
    (options: ToastOptions): string => {
      const id =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? `toast-${crypto.randomUUID()}`
          : `toast-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

      const tone = options.tone ?? "neutral";
      const durationMs = options.durationMs ?? (tone === "danger" ? 6000 : 3600);

      const nextItem: ToastItem = {
        ...options,
        id,
        tone,
        durationMs,
      };

      setToasts((prev) => {
        const keepCount = Math.max(maxToasts - 1, 0);
        const evicted = prev.slice(0, Math.max(prev.length - keepCount, 0));
        for (const old of evicted) {
          clearToastTimer(old.id);
        }
        return [...prev.slice(-keepCount), nextItem];
      });

      if (durationMs > 0) {
        const timer = setTimeout(() => {
          dismiss(id);
        }, durationMs);
        toastTimers.set(id, timer);
      }

      return id;
    },
    [dismiss, maxToasts],
  );

  useEffect(() => {
    return () => {
      clear();
    };
  }, [clear]);

  return (
    <ToastContext.Provider value={{ toast, dismiss, clear }}>
      {children}
      <div
        aria-live="polite"
        aria-relevant="additions text"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2"
      >
        {toasts.map((item) => {
          const tone = item.tone ?? "neutral";
          return (
            <div
              key={item.id}
              role={tone === "danger" ? "alert" : "status"}
              className={cn(
                "animate-msg-enter pointer-events-auto flex items-start justify-between gap-3 rounded-2xl border bg-white/95 p-3.5 shadow-lg backdrop-blur dark:bg-slate-900/95",
                TONE_BORDER[tone],
              )}
            >
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-center gap-2">
                  <Badge tone={tone} dot>
                    {TONE_LABEL[tone]}
                  </Badge>
                  <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                    {item.title}
                  </p>
                </div>
                {item.description && (
                  <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                    {item.description}
                  </p>
                )}
                {item.actionLabel && item.onAction && (
                  <button
                    type="button"
                    onClick={() => {
                      item.onAction?.();
                      dismiss(item.id);
                    }}
                    className="pt-0.5 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    {item.actionLabel}
                  </button>
                )}
              </div>

              <button
                type="button"
                onClick={() => dismiss(item.id)}
                aria-label="Dismiss notification"
                className="rounded-lg px-1.5 py-0.5 text-xs text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              >
                ×
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return ctx;
}