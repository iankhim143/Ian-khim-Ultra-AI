import { NAV_MODULES, type ModuleId, type NavGroup } from "../types/navigation";
import { ModuleIcon } from "./Icons";

interface SidebarProps {
  activeModule: ModuleId;
  onSelectModule: (id: ModuleId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const GROUPS: NavGroup[] = ["Core", "Project & Code", "Intelligence & Runtime"];

export function Sidebar({
  activeModule,
  onSelectModule,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const handleSelect = (id: ModuleId) => {
    onSelectModule(id);
    onCloseMobile();
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`ide-sidebar ${mobileOpen ? "ide-sidebar--open" : ""}`}
      >
        <div className="sidebar-brand">
          <div className="sidebar-brand-mark">IU</div>
          <div>
            <div className="sidebar-brand-name">IANKHIM ULTRA</div>
            <div className="sidebar-brand-sub">Roblox Studio AI IDE</div>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Primary module navigation">
          {GROUPS.map((group) => {
            const items = NAV_MODULES.filter((m) => m.group === group);
            return (
              <div key={group} className="nav-group">
                <div className="nav-group-label">{group}</div>
                <ul className="nav-list">
                  {items.map((item) => {
                    const isActive = item.id === activeModule;
                    return (
                      <li key={item.id}>
                        <button
                          type="button"
                          className={`nav-item ${isActive ? "nav-item--active" : ""}`}
                          aria-current={isActive ? "page" : undefined}
                          onClick={() => handleSelect(item.id)}
                        >
                          <span className="nav-item-icon">
                            <ModuleIcon id={item.id} size={16} />
                          </span>
                          <span className="nav-item-label">{item.label}</span>
                          <span
                            className={`nav-item-tag ${
                              item.status === "live"
                                ? "nav-item-tag--live"
                                : "nav-item-tag--preview"
                            }`}
                          >
                            {item.phaseLabel}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-footer-title">Independent Local AI</div>
          <div className="sidebar-footer-meta">
            Zero paid cloud APIs · CPU-first GGUF
          </div>
        </div>
      </aside>
    </>
  );
}
