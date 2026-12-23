import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import nexusLogo from "@/assets/nexus-logo.svg";
import { CodeBlock } from "@/components/ui/CodeBlock";
import type { ChatMessage } from "../api/types";

interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
    };
  }, []);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      timerRef.current = window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Ignore clipboard permission errors
    }
  };

  if (message.role === "user") {
    return (
      <div className="animate-msg-enter flex justify-end">
        <div className="max-w-[75%] rounded-3xl bg-slate-100 px-5 py-3 text-[15px] leading-relaxed whitespace-pre-wrap text-slate-900 dark:bg-slate-800 dark:text-slate-100">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="animate-msg-enter group flex items-start gap-3.5">
      <img
        src={nexusLogo}
        alt="Nexus AI"
        className="mt-0.5 h-7 w-7 shrink-0 rounded-lg"
      />
      <div className="min-w-0 flex-1 text-[15px] leading-7 text-slate-800 dark:text-slate-200">
        {message.isStreaming && !message.content ? (
          <div className="flex items-center gap-2 py-1 text-sm text-slate-400">
            <span className="inline-block h-2 w-2 animate-ping rounded-full bg-slate-400" />
            <span>Thinking...</span>
          </div>
        ) : (
          <div className="space-y-3 text-[15px] leading-7 text-slate-800 dark:text-slate-200 [&_li]:ml-5 [&_li]:list-disc [&_ol>li]:list-decimal [&_p]:leading-7">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{ code: CodeBlock }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}
        {message.isStreaming && message.content && (
          <span className="ml-1 inline-block h-4 w-2 animate-pulse rounded-xs bg-slate-400 align-middle" />
        )}
        {!message.isStreaming && message.content && (
          <div className="mt-1.5 opacity-0 transition duration-150 group-hover:opacity-100">
            <button
              type="button"
              onClick={() => void handleCopy()}
              className="rounded-md px-2 py-0.5 text-xs text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}