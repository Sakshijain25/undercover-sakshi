import { useCallback, useEffect, useState } from "react";
import { errorMessage } from "./api";

/** Load data when the loader changes, again on reload, and every so often if asked. */
export function useLoad<T>(load: () => Promise<T>, everyMs?: number) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const [version, setVersion] = useState(0);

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
    if (!everyMs) return;
    const timer = setInterval(() => {
      setVersion((v) => v + 1);
    }, everyMs);
    return () => {
      clearInterval(timer);
    };
  }, [everyMs]);

  const reload = useCallback(() => {
    setVersion((v) => v + 1);
  }, []);

  return { data, error, reload };
}
