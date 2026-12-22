import type { BackendStatusState } from "../hooks/useBackendStatus";
import type { NavModule } from "../types/navigation";
import { MenuIcon, RefreshIcon } from "./Icons";

interface TopBarProps {
  currentModule: NavModule;
  backend: BackendStatusState;
  onToggleMobileNav: () => void;
}

export function TopBar({ currentModule, backend, onToggleMobileNav }: TopBarProps) {
  const { connection, health, systemInfo, refresh } = backend;

  const statusLabel =
    connection === "online"
      ? "API ONLINE"
      : connection === "loading"
        ? "CHECKING"
        : "API OFFLINE";

  const dotClass =
    connection === "online"
      ? "status-dot status-dot--ok"
      : connection === "loading"
        ? "status-dot status-dot--loading"
        : "status-dot status-dot--error";

  return (
    <header className="ide-topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="icon-btn mobile-menu-btn"
          onClick={onToggleMobileNav}
          aria-label="Toggle navigation menu"
        >
          <MenuIcon size={18} />
        </button>

        <div className="topbar-breadcrumb">
          <span className="topbar-brand-pill">IANKHIM ULTRA</span>
          <span className="topbar-sep">/</span>
          <h1 className="topbar-module-title">{currentModule.label}</h1>
          <span className="phase-pill">
            {health?.phase ?? "phase-4-inference"}
          </span>
        </div>
      </div>

      <div className="topbar-right">
        {systemInfo && (
          <div className="telemetry-chip" title="Active deployment and hardware profile">
            <span>{systemInfo.deployment_mode.toUpperCase()}</span>
            <span>·</span>
            <span>{systemInfo.inference_device.toUpperCase()}</span>
            <span>·</span>
            <span>{systemInfo.inference_threads}T</span>
          </div>
        )}

        <div className="status-badge" aria-live="polite">
          <span className={dotClass} />
          <span>{statusLabel}</span>
        </div>

        <button
          type="button"
          className="icon-btn"
          onClick={refresh}
          disabled={connection === "loading"}
          title="Refresh backend health and system info"
          aria-label="Refresh backend status"
        >
          <RefreshIcon size={14} />
        </button>
      </div>
    </header>
  );
}
