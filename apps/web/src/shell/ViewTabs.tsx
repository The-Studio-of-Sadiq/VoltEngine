import { useApp, type PageId } from "../app/controller";
import { Icon } from "./icons";

/** Open files, then the views of the active file. */
export function ViewTabs() {
  const { activeTabId, closeTab, currentFileName, dirty, enterMode, grid, mode, page, showPage, switchTab, tabs } = useApp();
  const view = (id: PageId, label: string) => (
    <button type="button" className="view-tab" data-view={id} aria-current={page === id ? "page" : undefined} onClick={() => showPage(id)}>{label}</button>
  );
  return (
    <nav className="view-tabs" aria-label="Workspace views">
      {view("overview", "Overview")}
      {tabs.map((tab) => {
        const active = tab.id === activeTabId;
        const label = active ? currentFileName ?? grid.name ?? grid.id : tab.fileName ?? tab.grid.name ?? tab.grid.id;
        const on = active && !page && mode !== "tcc" && mode !== "all";
        return (
          <span key={tab.id} className="view-tab file" aria-current={on ? "page" : undefined}>
            <button type="button" title={tab.filePath ?? label} onClick={() => { if (active) enterMode("build"); else switchTab(tab.id); }}>
              {(active ? dirty : tab.dirty) && <i className="unsaved" role="img" aria-label="Unsaved changes" />}{label}
            </button>
            {tabs.length > 1 && <button type="button" className="tab-close" aria-label={`Close ${label}`} onClick={() => closeTab(tab.id)}><Icon name="more" size={12} /></button>}
          </span>
        );
      })}
      {view("lf", "Load Flow")}
      {view("sc", "Short Circuit")}
      {view("bom", "BOM")}
      {view("data", "Data")}
    </nav>
  );
}
