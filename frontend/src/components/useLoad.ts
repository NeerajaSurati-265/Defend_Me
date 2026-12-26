import { useCallback, useEffect, useState } from "react";
import { call } from "../api";

/** Load data for a screen, with loading and error states and a way to try again. */
export function useLoad<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [loaded, setLoaded] = useState(false); // true even when the answer is null
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (path === null) return;
    let current = true;
    setError(null);
    call<T>(path)
      .then((result) => {
        if (!current) return;
        setData(result);
        setLoaded(true);
      })
      .catch((problem: Error) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [path, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  return { data, loaded, error, reload, setData };
}
