import "./app/apiToken";
import "./app/apiToken";
import { ReactFlowProvider } from "@xyflow/react";
import { createRoot } from "react-dom/client";
import { useEffect } from "react";
import { AppContext, useController } from "./app/controller";
import { palette } from "./app/helpers";
import { SldCanvas } from "./canvas/SldCanvas";
import { ErrorBoundary } from "./ErrorBoundary";
import { HiddenInputs } from "./panels/HiddenInputs";
import { CommandSearch } from "./shell/CommandSearch";
import { CoordinationPlot } from "./shell/CoordinationPlot";
import { Dock } from "./shell/Dock";
import { Drawer } from "./shell/Drawer";
import { Inspector } from "./shell/Inspector";
import { NavRibbon } from "./shell/NavRibbon";
import { Page } from "./shell/pages/Page";
import { ProjectTree } from "./shell/ProjectTree";
import { StatusBar } from "./shell/StatusBar";
import { StudyCatalogue } from "./shell/StudyCatalogue";
import { TitleBar } from "./shell/TitleBar";
import { EquipmentEditor } from "./shell/editor/EquipmentEditor";
import { ViewTabs } from "./shell/ViewTabs";
import { useEditor } from "./store";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-700.css";
import "@xyflow/react/dist/style.css";
import "./style.css";

/** Expand chevron shown at the shell edge while a panel is collapsed. */
function ExpandTab({ side, onExpand }: { side: "left" | "right"; onExpand: () => void }) {
  return (
    <button type="button" className={`expand-tab ${side}`} aria-label={side === "left" ? "Expand left panel" : "Expand right panel"} title={side === "left" ? "Expand left panel" : "Expand right panel"} onClick={onExpand}>
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        {side === "left" ? <polyline points="12 6 4 8 12 10" /> : <polyline points="4 6 12 8 4 10" />}
      </svg>
    </button>
  );
}

function applySizes({ panelLeftWidth, panelRightWidth, dockHeight, ribbonCompact, collapsed }: {
  panelLeftWidth: number; panelRightWidth: number; dockHeight: number; ribbonCompact: boolean;
  collapsed: { left: boolean; right: boolean; dock: boolean };
}) {
  document.documentElement.style.setProperty("--workspace-left", `${panelLeftWidth}px`);
  document.documentElement.style.setProperty("--workspace-right", `${panelRightWidth}px`);
  document.documentElement.style.setProperty("--workspace-dock", `${dockHeight}px`);
  document.documentElement.style.setProperty("--workspace-ribbon", `${ribbonCompact ? 36 : 98}px`);
  document.documentElement.classList.toggle("collapsed-left", collapsed.left);
  document.documentElement.classList.toggle("collapsed-right", collapsed.right);
  document.documentElement.classList.toggle("collapsed-dock", collapsed.dock);
  document.documentElement.classList.toggle("ribbon-compact", ribbonCompact);
}

function App() {
  const controller = useController();
  const tool = useEditor((state) => state.tool);
  const { addElement, checked, enterMode, mode, notice, page, panning, violations } = controller;
  const {
    panelLeftWidth, panelRightWidth, dockHeight, ribbonCompact, collapsed,
  } = useEditor((state) => state.workspace);

  useEffect(() => {
    applySizes({ panelLeftWidth, panelRightWidth, dockHeight, ribbonCompact, collapsed });
  }, [panelLeftWidth, panelRightWidth, dockHeight, ribbonCompact, collapsed.left, collapsed.right, collapsed.dock]);

  return (
    <AppContext.Provider value={controller}>
      <div className={`app-shell${page ? " paged" : ""}`}>
        {collapsed.left && <ExpandTab side="left" onExpand={() => useEditor.getState().collapsePanel("left", false)} />}
        <TitleBar />
        <NavRibbon />
        <HiddenInputs />
        <ProjectTree />
        {collapsed.right && <ExpandTab side="right" onExpand={() => useEditor.getState().collapsePanel("right", false)} />}
        <main className="center-panel">
          <ViewTabs />
          {page ? <Page id={page} /> : <div className="stage">
            {mode === "all" ? <StudyCatalogue />
              : mode === "tcc" ? <CoordinationPlot />
              : <ReactFlowProvider><SldCanvas onPlace={addElement} toolLabel={palette.find((item) => item.kind === tool)?.label ?? ""}
                  panning={panning} problems={!checked ? "Not checked yet" : `${violations.length} ${violations.length === 1 ? "violation" : "violations"}`} onEdit={() => enterMode("build")} onOpenEditor={controller.openEditor} /></ReactFlowProvider>}
            {notice && <div className="notice" role="alert">{notice}</div>}
          </div>}
          {!page && mode !== "build" && <Dock />}
        </main>
        {!page && <Inspector />}
        <StatusBar />
        <Drawer />
        <CommandSearch />
        <EquipmentEditor />
      </div>
    </AppContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<ErrorBoundary><App /></ErrorBoundary>);
