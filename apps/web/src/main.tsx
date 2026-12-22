import "./app/apiToken";
import { ReactFlowProvider } from "@xyflow/react";
import { createRoot } from "react-dom/client";
import { AppContext, useController } from "./app/controller";
import { palette } from "./app/helpers";
import { SldCanvas } from "./canvas/SldCanvas";
import { ErrorBoundary } from "./ErrorBoundary";
import { HiddenInputs } from "./panels/HiddenInputs";
import { WorkspaceTabs } from "./panels/WorkspaceTabs";
import { CommandSearch } from "./shell/CommandSearch";
import { CoordinationPlot } from "./shell/CoordinationPlot";
import { Dock } from "./shell/Dock";
import { Drawer } from "./shell/Drawer";
import { Inspector } from "./shell/Inspector";
import { ModelTree } from "./shell/ModelTree";
import { StatusBar } from "./shell/StatusBar";
import { StudyBar } from "./shell/StudyBar";
import { StudyCatalogue } from "./shell/StudyCatalogue";
import { TitleBar } from "./shell/TitleBar";
import { useEditor } from "./store";
import "@fontsource/barlow/latin-400.css";
import "@fontsource/barlow/latin-500.css";
import "@fontsource/barlow/latin-600.css";
import "@xyflow/react/dist/style.css";
import "./style.css";

function App() {
  const controller = useController();
  const tool = useEditor((state) => state.tool);
  const { addElement, mode, notice, tabs } = controller;
  return (
    <AppContext.Provider value={controller}>
      <div className="app-shell">
        <TitleBar />
        <StudyBar />
        <HiddenInputs />
        <ModelTree />
        <main className="center-panel">
          {tabs.length > 1 && <WorkspaceTabs />}
          <div className="stage">
            {mode === "all" ? <StudyCatalogue />
              : mode === "tcc" ? <CoordinationPlot />
              : <ReactFlowProvider><SldCanvas onPlace={addElement} toolLabel={palette.find((item) => item.kind === tool)?.label ?? ""} /></ReactFlowProvider>}
            {notice && <div className="notice" role="alert">{notice}</div>}
          </div>
          <Dock />
        </main>
        <Inspector />
        <StatusBar />
        <Drawer />
        <CommandSearch />
      </div>
    </AppContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<ErrorBoundary><App /></ErrorBoundary>);
