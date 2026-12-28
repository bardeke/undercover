import { useCallback, useEffect, useState } from "react";

export const POLL_MS = 2000;

interface Loaded<T> {
  data: T | undefined;
  failed: boolean;
  reload: () => void;
}

interface Result<T> {
  load?: () => Promise<T>;
  data?: T;
  failed: boolean;
}

// Loads once, or every `pollMs` when given. Pass a function that keeps its
// identity, such as one from the api module or from useCallback: a new function
// is a new thing to load.
export function useApi<T>(load: () => Promise<T>, pollMs?: number): Loaded<T> {
  const [result, setResult] = useState<Result<T>>({ failed: false });
  const [loads, setLoads] = useState(0);

  useEffect(() => {
    let active = true;
    const fetchNow = () => {
      load().then(
        (data) => {
          if (active) setResult({ load, data, failed: false });
        },
        () => {
          if (active) setResult((last) => ({ ...last, load, failed: true }));
        },
      );
    };
    fetchNow();
    const timer = pollMs ? setInterval(fetchNow, pollMs) : undefined;
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [load, pollMs, loads]);

  const reload = useCallback(() => {
    setLoads((count) => count + 1);
  }, []);
  const current = result.load === load;
  return {
    data: current ? result.data : undefined,
    failed: current && result.failed,
    reload,
  };
}
