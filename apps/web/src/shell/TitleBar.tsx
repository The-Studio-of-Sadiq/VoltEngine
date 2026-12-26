import { useApp } from "../app/controller";
import { LANGUAGES } from "../model/i18n";
import { isTauri, windowClose, windowMinimize, windowToggleMaximize } from "../platform";
import { Icon } from "./icons";
import { Item, Menu } from "./Menu";
import { NAV } from "./NavRibbon";
import { PAGE_TITLES } from "./pages/titles";

const SOLVER = { ready: "Solver ready", warming: "Solver warming up…", starting: "Solver starting…", offline: "Solver offline" } as const;
const RUN = { build: "Run Load Flow", lf: "Run Load Flow", sc: "Run Short Circuit", tcc: "Check Coordination", arc: "Run Arc Flash", all: "Run Study" } as const;

export function TitleBar() {
  const app = useApp();
  const { busy, lang, mode, nav, page, relays, selected, selectedAnnotation, setCommandOpen, setDrawer, setLang, setNav, setSymbolStyle, setTheme, solverStatus, symbolStyle, t, tccBusy, theme, windowMaximized } = app;
  const working = busy || tccBusy;
  return (
    <header className="titlebar">
      <div className="titlebar-brand" data-tauri-drag-region onDoubleClick={() => void windowToggleMaximize()}>
        <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M13 2 5 14h6l-1 8 9-13h-6l1-7z" fill="var(--act)" /></svg>
        VoltEngine
      </div>
      <span className="titlebar-crumb">/&ensp;{page ? PAGE_TITLES[page] : NAV.find(([id]) => id === nav)?.[1]}</span>
      <nav className="app-menus" aria-label="Application menus">
        <Menu label="File">
          <Item onClick={app.triggerOpen} keys="Ctrl O">Open…</Item>
          <Item onClick={() => void app.save(false)} keys="Ctrl S">{t("chrome.save", "Save")}</Item>
          <Item onClick={() => void app.save(true)} keys="Ctrl Shift S">Save as…</Item>
          <Item onClick={app.duplicateCurrentIntoTab}>Copy into a new tab</Item>
          <Item onClick={() => setDrawer("project")}>Project and versions…</Item>
          <hr />
          <Item onClick={() => app.rawInput.current?.click()} disabled={busy}>Import PSS/E RAW…</Item>
          <Item onClick={() => app.cgmesInput.current?.click()} disabled={busy}>Import CGMES (CIM)…</Item>
          <Item onClick={() => app.dxfInput.current?.click()} disabled={busy}>Import DXF…</Item>
          <Item onClick={() => app.compareInput.current?.click()} disabled={busy}>Compare with a file…</Item>
          <hr />
          <Item onClick={() => setNav("reports")}>Export and reports</Item>
          <Item onClick={() => setNav("benchmarks")}>Example networks</Item>
        </Menu>
        <Menu label="Edit">
          <Item onClick={app.undo} keys="Ctrl Z">{t("chrome.undo", "Undo")}</Item>
          <Item onClick={app.redo} keys="Ctrl Y">{t("chrome.redo", "Redo")}</Item>
          {app.diagramOnScreen ? <>
            <Item onClick={app.removeFromActiveDiagram} disabled={!app.selectedOnDiagram || selected?.kind === "line" || selected?.kind === "switch"} keys="Del">Remove from diagram</Item>
            <Item onClick={app.deleteSelectedFromNetwork} disabled={!selected && !selectedAnnotation}>Delete from network</Item>
          </> : app.selectedSubstation ? (
            <Item onClick={app.removeSelected} keys="Del">Remove grouping</Item>
          ) : <Item onClick={app.removeSelected} disabled={!selected && !selectedAnnotation} keys="Del">Delete</Item>}
          <Item onClick={app.rotateSelected} disabled={app.overviewOnScreen || !selected || selected.kind === "line" || selected.kind === "switch" || !app.selectedOnDiagram} keys="R">Rotate symbol</Item>
          <Item onClick={app.addNote}>Add note</Item>
          <Item onClick={() => void app.autoLayout()} disabled={busy}>Tidy layout</Item>
        </Menu>
        <Menu label="View">
          <Item onClick={() => setDrawer("project")}>Project and versions…</Item>
          <Item onClick={() => setDrawer("packs")}>Standards and catalogue…</Item>
          <Item onClick={() => setDrawer("outputs")}>Costing and reports…</Item>
          <Item onClick={() => setDrawer("ai")}>AI assistant…</Item>
          <Item onClick={() => setDrawer("script")}>Script…</Item>
          <Item onClick={() => setDrawer("mcp")}>Agent tools (MCP)…</Item>
        </Menu>
        <Menu label="Help">
          <Item onClick={() => setCommandOpen(true)} keys="Ctrl K">Search commands</Item>
          <div className="menu-note"><b>F5</b> run this view<br /><b>F6</b> short circuit<br /><b>R</b> rotate, <b>Del</b> delete<br /><b>Esc</b> cancel placing</div>
        </Menu>
      </nav>
      <button type="button" className="titlebar-search" onClick={() => setCommandOpen(true)}><Icon name="search" size={14} />Search or run a command<kbd>Ctrl + K</kbd></button>
      <button type="button" className="icon-button outlined" aria-label="AI assistant" title="AI assistant" onClick={() => setDrawer("ai")}><Icon name="spark" size={14} /></button>
      <span className={`chip solver-chip ${solverStatus === "ready" ? "" : solverStatus === "offline" ? "red" : "amber"}`} role="status">{SOLVER[solverStatus]}</span>
      <button type="button" className="primary-button" title="F5" disabled={working || (mode === "tcc" && !relays.length)} onClick={() => app.runMode(mode === "build" ? "lf" : mode)}><Icon name="bolt" size={14} />{working ? "Running…" : RUN[mode]}</button>
      <Menu className="app-menu settings-menu" title="Settings" label={<Icon name="gear" size={18} />}>
        <Item checked={theme === "light"} onClick={() => setTheme("light")}>Light theme</Item>
        <Item checked={theme === "dark"} onClick={() => setTheme("dark")}>Dark theme</Item>
        <hr />
        <Item checked={symbolStyle === "iec"} onClick={() => setSymbolStyle("iec")}>IEC 60617 symbols</Item>
        <Item checked={symbolStyle === "ieee"} onClick={() => setSymbolStyle("ieee")}>IEEE 315 symbols</Item>
        <hr />
        {LANGUAGES.map(({ id, name }) => <Item key={id} checked={lang === id} onClick={() => setLang(id)}>{name}</Item>)}
      </Menu>
      {isTauri() && <div className="window-controls">
        <button type="button" className="win-btn" aria-label="Minimise" onClick={() => void windowMinimize()}><svg width="11" height="11" viewBox="0 0 11 11" aria-hidden="true"><path d="M1 5.5h9" stroke="currentColor" strokeWidth="1.2" /></svg></button>
        <button type="button" className="win-btn" aria-label={windowMaximized ? "Restore" : "Maximise"} onClick={() => void windowToggleMaximize()}>
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none" stroke="currentColor" strokeWidth="1.1" aria-hidden="true">{windowMaximized ? <><rect x="1" y="3" width="6" height="6" /><path d="M3 3V1h7v7H8" /></> : <rect x="1.5" y="1.5" width="8" height="8" />}</svg>
        </button>
        <button type="button" className="win-btn win-close" aria-label="Close" onClick={() => void windowClose()}><svg width="11" height="11" viewBox="0 0 11 11" aria-hidden="true"><path d="M1.5 1.5l8 8m0-8l-8 8" stroke="currentColor" strokeWidth="1.2" /></svg></button>
      </div>}
    </header>
  );
}
