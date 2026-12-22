import type { BackendStatusState } from "../hooks/useBackendStatus";

interface StatusBarProps {
  backend: BackendStatusState;
}

export function StatusBar({ backend }: StatusBarProps) {
  const { connection, health, systemInfo, lastCheckedAt } = backend;

  return (
    <footer className="ide-statusbar">
      <div className="statusbar-group">
        <span>Your Roblox Development Intelligence</span>
        <span className="statusbar-sep">·</span>
        <span>v{health?.version ?? "0.10.0"}</span>
        {systemInfo && (
          <>
            <span className="statusbar-sep">·</span>
            <span>
              Adapter: {systemInfo.inference_provider} ({systemInfo.default_model})
            </span>
          </>
        )}
      </div>
      <div className="statusbar-group">
        <span>DB: {systemInfo?.database_ready ? "SQLite WAL" : "Offline"}</span>
        <span className="statusbar-sep">·</span>
        <span>RAG: Phase 5</span>
        <span className="statusbar-sep">·</span>
        <span>
          Sync: {connection === "online" && lastCheckedAt ? lastCheckedAt : connection}
        </span>
      </div>
    </footer>
  );
}
