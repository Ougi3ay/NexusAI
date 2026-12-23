import { useEffect, useRef, useState, type HTMLAttributes } from "react";
import Prism from "prismjs";
import "prismjs/themes/prism-okaidia.css";
import { cn } from "./cn";

interface CodeBlockProps extends HTMLAttributes<HTMLElement> {
  inline?: boolean;
}

export function CodeBlock({ inline, className, children, ...props }: CodeBlockProps) {
  const codeRef = useRef<HTMLElement | null>(null);
  const [copied, setCopied] = useState(false);

  const rawText = String(children ?? "").replace(/\n$/, "");
  const langMatch = /language-([a-zA-Z0-9_-]+)/.exec(className ?? "");
  const isBlock = !inline && (Boolean(langMatch) || rawText.includes("\n"));
  const language = langMatch?.[1] ?? "text";

  useEffect(() => {
    if (isBlock && codeRef.current) {
      Prism.highlightElement(codeRef.current);
    }
  }, [isBlock, rawText, language]);

  if (!isBlock) {
    return (
      <code
        className={cn(
          "rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[0.875em] text-slate-900 dark:bg-slate-800/90 dark:text-slate-100",
          className,
        )}
        {...props}
      >
        {children}
      </code>
    );
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(rawText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1400);
    } catch {
      // Ignore clipboard permission errors
    }
  };

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-slate-800 bg-[#272822]">
      <div className="flex items-center justify-between border-b border-slate-700/70 bg-slate-900/90 px-3 py-1.5 text-[11px] text-slate-400">
        <span className="font-mono uppercase">{language}</span>
        <button
          type="button"
          onClick={() => void handleCopy()}
          className="rounded px-1.5 py-0.5 text-slate-300 transition hover:bg-slate-800 hover:text-white"
        >
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="m-0 overflow-x-auto p-3.5 text-[13px] leading-relaxed">
        <code ref={codeRef} className={cn(`language-${language}`, className)} {...props}>
          {rawText}
        </code>
      </pre>
    </div>
  );
}