import { Badge } from "@/components/ui";
import type { StreamTiming } from "../api/types";
import { formatDurationMs } from "../timingStorage";

interface MessageTimingBadgeProps {
  role: "system" | "user" | "assistant" | "tool";
  timing?: StreamTiming | null;
}

export function MessageTimingBadge({ role, timing }: MessageTimingBadgeProps) {
  if (role !== "assistant" || !timing) return null;

  const totalLabel = formatDurationMs(timing.total_ms);
  const ttftLabel = formatDurationMs(timing.first_delta_ms ?? timing.first_event_ms);

  if (!totalLabel && !ttftLabel) return null;

  return (
    <Badge
      tone="neutral"
      title={timing.event_count !== undefined ? `Events: ${timing.event_count}` : undefined}
    >
      {totalLabel && <span>{totalLabel}</span>}
      {ttftLabel && <span>· TTFT {ttftLabel}</span>}
    </Badge>
  );
}