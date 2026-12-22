import { useCallback, useEffect, useState } from "react";
import { apiClient, type InferenceStatusPayload } from "../services/apiClient";

export interface InferenceStatusState {
  loading: boolean;
  status: InferenceStatusPayload | null;
  error: string | null;
  refresh: () => void;
}

export function useInferenceStatus(): InferenceStatusState {
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<InferenceStatusPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  const refresh = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await apiClient.getInferenceStatus(controller.signal);
        if (!active) return;
        setStatus(res);
      } catch (err) {
        if (!active) return;
        if (err instanceof DOMException && err.name === "AbortError") return;
        setStatus(null);
        setError(err instanceof Error ? err.message : "Failed to check inference status.");
      } finally {
        if (active) setLoading(false);
      }
    }

    void load();
    return () => {
      active = false;
      controller.abort();
    };
  }, [nonce]);

  return { loading, status, error, refresh };
}
