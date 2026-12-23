import "./app/apiToken";
import { ReactFlowProvider } from "@xyflow/react";
import { createRoot } from "react-dom/client";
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
import { CableLineEditor } from "./shell/CableLineEditor";
import { TransformerEditor } from "./shell/TransformerEditor";
import { ViewTabs } from "./shell/ViewTabs";
import { useEditor } from "./store";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-700.css";
import "@xyflow/react/dist/style.css";
import "./style.css";

function App() {
  const controller = useController();
  const tool = useEditor((state) => state.tool);
  const { addElement, checked, enterMode, mode, notice, page, panning, violations } = controller;
  return (
    <AppContext.Provider value={controller}>
      <div className={`app-shell${page ? " paged" : ""}`}>
        <TitleBar />
        <NavRibbon />
        <HiddenInputs />
        <ProjectTree />
        <main className="center-panel">
          <ViewTabs />
          {page ? <Page id={page} /> : <div className="stage">
            {mode === "all" ? <StudyCatalogue />
              : mode === "tcc" ? <CoordinationPlot />
              : <ReactFlowProvider><SldCanvas onPlace={addElement} toolLabel={palette.find((item) => item.kind === tool)?.label ?? ""}
                  panning={panning} problems={!checked ? "Not checked yet" : `${violations.length} ${violations.length === 1 ? "violation" : "violations"}`} onEdit={() => enterMode("build")} onOpenTransformer={controller.setEditorId} onOpenLine={controller.setLineEditorId} /></ReactFlowProvider>}
            {notice && <div className="notice" role="alert">{notice}</div>}
          </div>}
          {!page && mode !== "build" && <Dock />}
        </main>
        {!page && <Inspector />}
        <StatusBar />
        <Drawer />
        <CommandSearch />
        <TransformerEditor />
        <CableLineEditor />
      </div>
    </AppContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<ErrorBoundary><App /></ErrorBoundary>);
