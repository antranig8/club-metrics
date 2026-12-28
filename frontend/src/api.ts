import { useCallback, useEffect, useState } from "react";
import type { components } from "./schema";

export type Schema = components["schemas"];

export type Loaded<T> = { data?: T; error?: string; retry: () => void };

/** Load one address. A new address never shows the previous one's data. */
export function useApi<T>(path: string): Loaded<T> {
  const [state, setState] = useState<{ path: string; data?: T; error?: string }>({ path });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const cancel = new AbortController();
    setState({ path });
    load<T>(path, cancel.signal).then(
      (data) => setState({ path, data }),
      (error: Error) => cancel.signal.aborted || setState({ path, error: error.message }),
    );
    return () => cancel.abort();
  }, [path, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return state.path === path ? { data: state.data, error: state.error, retry } : { retry };
}

async function load<T>(path: string, signal: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { signal });
  } catch {
    throw new Error("The application's server is not running.");
  }
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : `status ${response.status}`;
  throw new Error(`The server answered: ${detail}.`);
}
