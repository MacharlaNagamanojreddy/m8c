import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, toApiError } from "../services/api";

interface AsyncState<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
  /** Replace the data locally (e.g. after a mutation) without refetching. */
  setData: (value: T) => void;
}

/**
 * Run an async loader on mount, whenever ``deps`` change, and on reload().
 * Results from superseded calls are ignored, so fast filter changes cannot show stale data.
 */
export function useAsync<T>(loader: () => Promise<T>, deps: readonly unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const callId = useRef(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  const run = useCallback(() => {
    const id = ++callId.current;
    setLoading(true);
    loaderRef
      .current()
      .then((result) => {
        if (id !== callId.current) return;
        setData(result);
        setError(null);
      })
      .catch((err: unknown) => {
        if (id !== callId.current) return;
        setError(toApiError(err));
      })
      .finally(() => {
        if (id === callId.current) setLoading(false);
      });
  }, []);

  const depsKey = JSON.stringify(deps);
  useEffect(() => {
    run();
  }, [run, depsKey]);

  return { data, error, loading, reload: run, setData };
}
