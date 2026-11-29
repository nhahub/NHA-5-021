import { useEffect, useRef, useState } from 'react';
import { analyzeError, submitAnalysis } from './analysisApi.js';

export function useAnalysis(mode) {
  const active = useRef(null);
  const [state, setState] = useState({});
  useEffect(() => () => active.current?.abort(), []);

  function reset() {
    active.current?.abort();
    active.current = null;
    setState({});
  }

  async function submit(payload, snapshot) {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setState({ pending: true });
    try {
      const result = await submitAnalysis(mode, payload, controller.signal);
      if (!controller.signal.aborted) setState({ completed: { ...snapshot, mode, result, timestamp: new Date().toISOString() } });
    } catch (error) {
      if (!controller.signal.aborted) setState({ error: analyzeError(error) });
    } finally {
      if (active.current === controller) active.current = null;
    }
  }

  return { ...state, reset, submit };
}
