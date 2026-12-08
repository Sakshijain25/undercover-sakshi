import { useCallback, useEffect, useState } from "react";
import { errorMessage } from "./api";

/**
 * Load data when the loader changes and on reload, and load it again every
 * so often for as long as `pollWhile` says the data is still changing.
 */
export function useLoad<T>(
  load: () => Promise<T>,
  pollWhile?: (data: T) => boolean,
  everyMs = 1000,
) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const [version, setVersion] = useState(0);
  const polling = data !== undefined && !!pollWhile?.(data);

  useEffect(() => {
    let current = true;
    load().then(
      (value) => {
        if (current) {
          setData(value);
          setError(undefined);
        }
      },
      (e: unknown) => {
        if (current) setError(errorMessage(e));
      },
    );
    return () => {
      current = false;
    };
  }, [load, version]);

  useEffect(() => {
    if (!polling) return;
    const timer = setInterval(() => {
      setVersion((v) => v + 1);
    }, everyMs);
    return () => {
      clearInterval(timer);
    };
  }, [polling, everyMs]);

  const reload = useCallback(() => {
    setVersion((v) => v + 1);
  }, []);

  return { data, error, reload };
}
