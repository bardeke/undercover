import { useCallback, useEffect, useState } from "react";
import { getJson } from "./api";

export const POLL_MS = 2000;

interface Loaded<T> {
  data: T | undefined;
  failed: boolean;
  reload: () => void;
}

interface Result<T> {
  path: string;
  data?: T;
  failed: boolean;
}

// Loads a path once, or every `pollMs` when given. A null path waits.
export function useApi<T>(path: string | null, pollMs?: number): Loaded<T> {
  const [result, setResult] = useState<Result<T>>({ path: "", failed: false });
  const [loads, setLoads] = useState(0);

  useEffect(() => {
    if (path === null) return;
    let active = true;
    const load = () => {
      getJson<T>(path).then(
        (data) => {
          if (active) setResult({ path, data, failed: false });
        },
        () => {
          if (active) setResult((last) => ({ ...last, path, failed: true }));
        },
      );
    };
    load();
    const timer = pollMs ? setInterval(load, pollMs) : undefined;
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [path, pollMs, loads]);

  const reload = useCallback(() => {
    setLoads((count) => count + 1);
  }, []);
  const current = result.path === path;
  return {
    data: current ? result.data : undefined,
    failed: current && result.failed,
    reload,
  };
}
