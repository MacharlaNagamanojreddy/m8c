import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, toApiError } from "../services/api";

interface AsyncState<T> {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
}

/** Run an async loader on mount and on reload(); ignores results from stale calls. */
export function useAsync<T>(loader: () => Promise<T>): AsyncState<T> {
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

  useEffect(() => {
    run();
  }, [run]);

  return { data, error, loading, reload: run };
}
