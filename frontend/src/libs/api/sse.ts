import {
  ApiError,
  buildApiUrl,
  getAccessToken,
  notifyUnauthorized,
  parseErrorResponse,
  runSingleFlightRefresh,
} from "./client";
import type { SseEvent, SseOptions } from "./types";

export type { SseEvent, SseOptions };

function parseSseFrame(rawFrame: string): SseEvent | null {
  const lines = rawFrame.split("\n");
  let eventName = "message";
  let eventId: string | undefined;
  const dataLines: string[] = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) continue;

    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim() || "message";
    } else if (line.startsWith("id:")) {
      eventId = line.slice(3).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) return null;
  const data = dataLines.join("\n");
  if (data === "[DONE]") return null;

  return {
    event: eventName,
    data,
    ...(eventId !== undefined ? { id: eventId } : {}),
  };
}

export async function streamSse(path: string, options: SseOptions): Promise<void> {
  const {
    method = "POST",
    body,
    signal,
    skipAuth = false,
    skipRefresh = false,
    onData,
    onEvent,
  } = options;
  const url = buildApiUrl(path);

  const buildHeaders = (token: string | null): Headers => {
    const headers = new Headers({
      Accept: "text/event-stream",
      "X-Request-ID": crypto.randomUUID(),
    });
    if (body !== undefined) {
      headers.set("Content-Type", "application/json");
    }
    if (!skipAuth && token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    return headers;
  };

  const execute = () =>
    fetch(url, {
      method,
      headers: buildHeaders(getAccessToken()),
      credentials: "include",
      signal,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

  let response = await execute();

  if (response.status === 401 && !skipRefresh) {
    const nextToken = await runSingleFlightRefresh();
    if (nextToken) {
      response = await execute();
    } else {
      notifyUnauthorized();
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (!response.body) {
    throw new ApiError(
      "ReadableStream not supported by browser response",
      500,
      response.headers.get("X-Request-ID") ?? undefined,
    );
  }

  const requestId = response.headers.get("X-Request-ID") ?? undefined;
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const emitFrame = (rawFrame: string) => {
    const normalized = rawFrame.replace(/\r\n/g, "\n").trim();
    if (!normalized) return;
    const parsed = parseSseFrame(normalized);
    if (!parsed) return;
    onEvent?.({ ...parsed, ...(requestId ? { id: parsed.id ?? requestId } : {}) });
    onData?.(parsed.data);
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        emitFrame(frame);
      }
    }

    buffer += decoder.decode().replace(/\r\n/g, "\n");
    if (buffer.trim()) {
      emitFrame(buffer);
    }
  } finally {
    reader.releaseLock();
  }
}