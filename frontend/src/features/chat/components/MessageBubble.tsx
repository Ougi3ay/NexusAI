import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import nexusLogo from "@/assets/nexus-logo.svg";
import { Button, CodeBlock } from "@/components/ui";
import type { ChatMessage } from "../api/types";
import { MessageTimingBadge } from "./MessageTimingBadge";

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
        <div className="max-w-[78%] rounded-3xl bg-slate-100 px-5 py-3 text-[15px] leading-relaxed whitespace-pre-wrap text-slate-900 shadow-2xs dark:bg-slate-800 dark:text-slate-100">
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
        className="mt-0.5 h-7 w-7 shrink-0 rounded-lg ring-1 ring-slate-800/80"
      />
      <div className="min-w-0 flex-1 text-[15px] leading-7 text-slate-800 dark:text-slate-200">
        {message.isStreaming && !message.content ? (
          <div className="inline-flex items-center gap-2 rounded-full border border-slate-800/80 bg-slate-900/70 px-3 py-1.5 text-xs text-slate-400">
            <span className="inline-block h-2 w-2 animate-ping rounded-full bg-sky-400" />
            <span>Thinking...</span>
          </div>
        ) : (
          <div className="space-y-3 text-[15px] leading-7 text-slate-800 dark:text-slate-200 [&_li]:ml-5 [&_li]:list-disc [&_ol>li]:list-decimal [&_p]:leading-7 [&_table]:w-full [&_table]:border-collapse [&_table]:text-xs [&_td]:border [&_td]:border-slate-800 [&_td]:px-3 [&_td]:py-2 [&_th]:border [&_th]:border-slate-800 [&_th]:bg-slate-900 [&_th]:px-3 [&_th]:py-2 [&_th]:text-left">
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
          <div className="mt-2 flex flex-wrap items-center gap-2.5 text-xs text-slate-400">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => void handleCopy()}
              className="px-2 py-0.5 text-slate-400 opacity-75 group-hover:opacity-100"
            >
              {copied ? "Copied" : "Copy"}
            </Button>
            <MessageTimingBadge role={message.role} timing={message.timing} />
          </div>
        )}
      </div>
    </div>
  );
}