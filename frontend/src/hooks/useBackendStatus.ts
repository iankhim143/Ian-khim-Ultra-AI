import { useCallback, useEffect, useState } from "react";
import { apiClient, HealthPayload, SystemInfoPayload } from "../services/apiClient";

export type ConnectionState = "loading" | "online" | "offline";

export interface BackendStatusState {
  connection: ConnectionState;
  health: HealthPayload | null;
  systemInfo: SystemInfoPayload | null;
  errorMessage: string | null;
  lastCheckedAt: string | null;
  refresh: () => void;
}

export function useBackendStatus(): BackendStatusState {
  const [connection, setConnection] = useState<ConnectionState>("loading");
  const [health, setHealth] = useState<HealthPayload | null>(null);
  const [systemInfo, setSystemInfo] = useState<SystemInfoPayload | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  const refresh = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    async function fetchStatus() {
      setConnection("loading");
      setErrorMessage(null);
      try {
        const [healthRes, infoRes] = await Promise.all([
          apiClient.getHealth(controller.signal),
          apiClient.getSystemInfo(controller.signal),
        ]);
        if (!active) return;
        setHealth(healthRes);
        setSystemInfo(infoRes);
        setConnection("online");
        setLastCheckedAt(new Date().toLocaleTimeString());
      } catch (err) {
        if (!active) return;
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setHealth(null);
        setSystemInfo(null);
        setConnection("offline");
        setErrorMessage(err instanceof Error ? err.message : "Failed to reach backend API.");
        setLastCheckedAt(new Date().toLocaleTimeString());
      }
    }

    void fetchStatus();
    return () => {
      active = false;
      controller.abort();
    };
  }, [nonce]);

  return {
    connection,
    health,
    systemInfo,
    errorMessage,
    lastCheckedAt,
    refresh,
  };
}
