import { useEffect, useState } from 'react';

export function useCatalogRequest(load, query) {
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState(null);
  const retry = () => setAttempt((value) => value + 1);

  useEffect(() => {
    if (query === null) return undefined;
    const controller = new AbortController();
    load(query, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setSettled({ query, attempt, data });
      },
      (error) => {
        if (!controller.signal.aborted) setSettled({ query, attempt, error });
      },
    );
    return () => controller.abort();
  }, [load, query, attempt]);

  if (query === null) return { retry };
  if (!settled || settled.query !== query || settled.attempt !== attempt) return { loading: true, retry };
  return { ...settled, retry };
}
