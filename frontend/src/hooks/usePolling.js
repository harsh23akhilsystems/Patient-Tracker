import { useCallback, useEffect, useRef, useState } from 'react';

/** Calls fetcher(signal) now and then `intervalMs` after each response, so slow
 *  responses never overlap. Keeps the last good data when a request fails. */
export function usePolling(fetcher, intervalMs) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const version = useRef(0);

  // Data obtained elsewhere (e.g. a PATCH response) replaces the current data,
  // and any poll already in flight is ignored because it may be older.
  const replace = useCallback((next) => {
    version.current += 1;
    setData((previous) => (typeof next === 'function' ? next(previous) : next));
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    async function poll() {
      const startedAt = version.current;
      try {
        const next = await fetcher(controller.signal);
        if (controller.signal.aborted) return;
        if (startedAt === version.current) setData(next);
        setError(null);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(err);
      }
      timer = setTimeout(poll, intervalMs);
    }
    poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [fetcher, intervalMs]);

  return { data, error, replace };
}
