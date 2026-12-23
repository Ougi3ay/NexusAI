import type { ButtonHTMLAttributes } from "react";
import { cn } from "./cn";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "success" | "accent";
type ButtonSize = "sm" | "md" | "icon";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-slate-900 text-white hover:bg-slate-800 focus-visible:ring-slate-900/20 disabled:bg-slate-200 disabled:text-slate-400 dark:bg-slate-100 dark:text-slate-950 dark:hover:bg-white dark:focus-visible:ring-slate-100/25 dark:disabled:bg-slate-800 dark:disabled:text-slate-500",
  secondary:
    "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 hover:border-slate-300 focus-visible:ring-slate-900/10 disabled:border-slate-200/70 disabled:bg-slate-50 disabled:text-slate-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 dark:hover:border-slate-600 dark:disabled:border-slate-800 dark:disabled:bg-slate-900/60 dark:disabled:text-slate-500",
  ghost:
    "text-slate-600 hover:bg-slate-100 hover:text-slate-900 focus-visible:ring-slate-900/10 disabled:text-slate-400 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100 dark:disabled:text-slate-600",
  danger:
    "bg-rose-600 text-white hover:bg-rose-500 focus-visible:ring-rose-500/30 disabled:bg-rose-200 disabled:text-rose-700/60 dark:bg-rose-600 dark:text-white dark:hover:bg-rose-500 dark:disabled:bg-rose-950/70 dark:disabled:text-rose-300/50",
  success:
    "bg-emerald-600 text-white hover:bg-emerald-500 focus-visible:ring-emerald-500/30 disabled:bg-emerald-200 disabled:text-emerald-800/60 dark:bg-emerald-600 dark:text-white dark:hover:bg-emerald-500 dark:disabled:bg-emerald-950/70 dark:disabled:text-emerald-300/50",
  accent:
    "bg-indigo-600 text-white hover:bg-indigo-500 focus-visible:ring-indigo-500/30 disabled:bg-indigo-200 disabled:text-indigo-800/60 dark:bg-indigo-600 dark:text-white dark:hover:bg-indigo-500 dark:disabled:bg-indigo-950/70 dark:disabled:text-indigo-300/50",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "rounded-lg px-2.5 py-1.5 text-xs font-medium",
  md: "rounded-xl px-4 py-2 text-sm font-medium",
  icon: "h-8 w-8 rounded-full p-0",
};

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  disabled,
  type = "button",
  className,
  children,
  ...props
}: ButtonProps) {
  const isDisabled = Boolean(disabled || loading);

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={cn(
        "inline-flex shrink-0 items-center justify-center gap-2 select-none transition duration-150 focus:outline-none focus-visible:ring-2 disabled:cursor-not-allowed",
        size !== "icon" && "active:scale-[0.98] disabled:active:scale-100",
        VARIANT_CLASSES[variant],
        SIZE_CLASSES[size],
        className,
      )}
      {...props}
    >
      {loading && (
        <span
          aria-hidden="true"
          className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current/30 border-t-current"
        />
      )}
      {children}
    </button>
  );
}