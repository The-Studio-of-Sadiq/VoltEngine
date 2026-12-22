import { useApp } from "../app/controller";

export function WorkspaceTabs() {
  const {
    activeTabId,
    closeTab,
    currentFileName,
    dirty,
    duplicateCurrentIntoTab,
    grid,
    switchTab,
    tabs,
  } = useApp();

  return (
    <div className="workspace-tabs" role="tablist" aria-label="Workspace tabs">
      {tabs.map((tab) => {
        const isActive = tab.id === activeTabId;
        const label = isActive
          ? currentFileName ?? grid.name ?? grid.id
          : tab.fileName ?? tab.grid.name ?? tab.grid.id;
        const isDirty = isActive ? dirty : tab.dirty;
        return (
          <div className={`workspace-tab${isActive ? " active" : ""}`} key={tab.id} role="presentation">
            <button
              type="button"
              className="workspace-tab-main"
              role="tab"
              aria-selected={isActive}
              title={tab.filePath ?? label}
              onClick={() => switchTab(tab.id)}
            >
              {isDirty && <span className="workspace-tab-dot" aria-label="Unsaved changes">●</span>}
              <span className="workspace-tab-label">{label}</span>
            </button>
            <button
              type="button"
              className="workspace-tab-close"
              aria-label={`Close ${label}`}
              title="Close tab"
              onClick={(event) => {
                event.stopPropagation();
                closeTab(tab.id);
              }}
            >
              ×
            </button>
          </div>
        );
      })}
      <button type="button" className="workspace-tab-new" onClick={duplicateCurrentIntoTab}>+ New tab</button>
    </div>
  );
}
