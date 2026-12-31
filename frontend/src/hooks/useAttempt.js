import { useCallback, useState } from 'react';

/** Runs something the user asked for: `busy` meanwhile, and `problem` in words if it fails. */
export function useAttempt() {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);

  const attempt = useCallback(async (action) => {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (error) {
      setProblem(error.message);
    } finally {
      setBusy(false);
    }
  }, []);

  return { busy, problem, setProblem, attempt };
}
