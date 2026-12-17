import { useState } from "react";
import { Sidebar } from "./components/Sidebar";
import { StatusBar } from "./components/StatusBar";
import { TopBar } from "./components/TopBar";
import { useBackendStatus } from "./hooks/useBackendStatus";
import { DashboardPage } from "./pages/DashboardPage";
import {
  EditorPage,
  GameBuilderPage,
  KnowledgePage,
  ModelsPage,
  WorkspacePage,
} from "./pages/ModulePages";
import { ProjectsPage } from "./pages/ProjectsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { NAV_MODULES, type ModuleId } from "./types/navigation";

export function App() {
  const [activeModule, setActiveModule] = useState<ModuleId>("dashboard");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const backend = useBackendStatus();

  const currentModule =
    NAV_MODULES.find((mod) => mod.id === activeModule) ?? NAV_MODULES[0];

  function renderActivePage() {
    switch (activeModule) {
      case "dashboard":
        return <DashboardPage backend={backend} onNavigate={setActiveModule} />;
      case "workspace":
        return <WorkspacePage />;
      case "builder":
        return <GameBuilderPage />;
      case "projects":
        return <ProjectsPage />;
      case "editor":
        return <EditorPage />;
      case "knowledge":
        return <KnowledgePage />;
      case "models":
        return <ModelsPage backend={backend} />;
      case "settings":
        return <SettingsPage backend={backend} />;
    }
  }

  return (
    <div className="ide-shell">
      <Sidebar
        activeModule={activeModule}
        onSelectModule={setActiveModule}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      <div className="ide-main-column">
        <TopBar
          currentModule={currentModule}
          backend={backend}
          onToggleMobileNav={() => setMobileNavOpen((open) => !open)}
        />

        <main className="ide-content">{renderActivePage()}</main>

        <StatusBar backend={backend} />
      </div>
    </div>
  );
}

export default App;
