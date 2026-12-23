import { useCallback, useEffect, useState } from "react";
import api, { errorMessage } from "../services/api.js";

/** Loads a URL now and then every `ms` milliseconds. Call `reload()` to refresh straight away. */
export function usePolled(path, ms = 10000) {
  const [state, setState] = useState({ data: null, error: "" });
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api.get(path)
        .then((res) => alive && setState({ data: res.data, error: "" }))
        .catch((err) => alive && setState((s) => ({ ...s, error: errorMessage(err) })));
    load();
    const timer = setInterval(load, ms);
    return () => { alive = false; clearInterval(timer); };
  }, [path, ms, tick]);

  return { ...state, reload };
}
