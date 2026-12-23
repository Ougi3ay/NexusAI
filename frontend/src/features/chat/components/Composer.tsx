import { useEffect, useRef, type FormEvent, type KeyboardEvent } from "react";

interface ComposerProps {
  value: string;
  loading: boolean;
  disabled: boolean;
  canStop: boolean;
  onChange: (value: string) => void;
  onSubmit: (e: FormEvent) => void;
  onStop: () => void;
}

export function Composer({
  value,
  loading,
  disabled,
  canStop,
  onChange,
  onSubmit,
  onStop,
}: ComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [value]);

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!disabled && value.trim()) {
        textareaRef.current?.form?.requestSubmit();
      }
    }
  };

  return (
    <div className="shrink-0 bg-white px-4 pt-2 pb-4 dark:bg-slate-950">
      <form
        onSubmit={onSubmit}
        className="mx-auto flex max-w-3xl items-end gap-2 rounded-3xl border border-slate-300 bg-slate-50 px-4 py-2.5 shadow-xs transition duration-150 focus-within:border-slate-400 focus-within:bg-white focus-within:shadow-sm dark:border-slate-700 dark:bg-slate-900 dark:focus-within:border-slate-600 dark:focus-within:bg-slate-900"
      >
        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Message Nexus AI..."
          disabled={disabled}
          className="max-h-44 flex-1 resize-none bg-transparent py-1 text-[15px] text-slate-900 placeholder-slate-400 focus:outline-none disabled:opacity-60 dark:text-slate-100"
        />

        {canStop ? (
          <button
            type="button"
            onClick={onStop}
            title="Stop generating"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs text-white transition hover:bg-slate-700 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-white"
          >
            ■
          </button>
        ) : (
          <button
            type="submit"
            disabled={loading || disabled || !value.trim()}
            title="Send message"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-900 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:bg-slate-300 dark:bg-slate-100 dark:text-slate-900 dark:hover:bg-white dark:disabled:bg-slate-700 dark:disabled:text-slate-400"
          >
            ↑
          </button>
        )}
      </form>
      <p className="mt-2 text-center text-[11px] text-slate-400 dark:text-slate-500">
        Enter to send • Shift+Enter for new line • Checkpointed via LangGraph
      </p>
    </div>
  );
}