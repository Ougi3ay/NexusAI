import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/libs/api/client";
import { executeTool, listTools } from "../api/client";
import type { ToolCallResult, ToolSpec } from "../api/types";

const DEFAULT_PAYLOADS: Record<string, string> = {
  python_sandbox: JSON.stringify(
    { code: "result = sum(x * x for x in range(1, 6))\nprint(result)" },
    null,
    2,
  ),
  http_request: JSON.stringify(
    { method: "GET", url: "https://httpbin.org/get" },
    null,
    2,
  ),
};

export function useToolRunner() {
  const [tools, setTools] = useState<ToolSpec[]>([]);
  const [selectedName, setSelectedName] = useState<string>("");
  const [argsJson, setArgsJson] = useState<string>("{}");
  const [approved, setApproved] = useState<boolean>(false);
  const [running, setRunning] = useState<boolean>(false);
  const [result, setResult] = useState<ToolCallResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    listTools()
      .then((items) => {
        if (!mountedRef.current) return;
        setTools(items);
        if (items.length > 0) {
          const first = items[0];
          setSelectedName(first.name);
          setArgsJson(DEFAULT_PAYLOADS[first.name] ?? "{}");
        }
      })
      .catch((err: unknown) => {
        if (!mountedRef.current) return;
        setError(err instanceof ApiError ? err.message : "Failed to load tool registry");
      });
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const selectedTool = tools.find((t) => t.name === selectedName) ?? null;

  const selectTool = useCallback((name: string) => {
    setSelectedName(name);
    setResult(null);
    setError(null);
    setApproved(false);
    setArgsJson(DEFAULT_PAYLOADS[name] ?? "{}");
  }, []);

  const runSelectedTool = useCallback(async () => {
    if (!selectedName || running) return;

    setError(null);
    setResult(null);

    let parsedArgs: Record<string, unknown>;
    try {
      const value = JSON.parse(argsJson) as unknown;
      if (!value || typeof value !== "object" || Array.isArray(value)) {
        setError("Arguments must be a JSON object.");
        return;
      }
      parsedArgs = value as Record<string, unknown>;
    } catch {
      setError("Arguments must be valid JSON.");
      return;
    }

    setRunning(true);
    try {
      const execResult = await executeTool({
        name: selectedName,
        arguments: parsedArgs,
      });
      if (!mountedRef.current) return;
      setResult(execResult);
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err instanceof ApiError ? err.message : "Tool execution request failed");
    } finally {
      if (mountedRef.current) {
        setRunning(false);
      }
    }
  }, [argsJson, running, selectedName]);

  return {
    tools,
    selectedTool,
    selectedName,
    argsJson,
    setArgsJson,
    approved,
    setApproved,
    running,
    result,
    error,
    selectTool,
    runSelectedTool,
  };
}