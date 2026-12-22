import type { ReactNode } from "react";
import { useApp } from "../app/controller";
import { benchmarks } from "../app/helpers";
import { isTauri, windowClose, windowMinimize, windowToggleMaximize } from "../platform";

function Menu({ label, children }: { label: string; children: ReactNode }) {
  return (
    <details
      className="app-menu"
      name="app-menu"
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) event.currentTarget.open = false; }}
      onKeyDown={(event) => { if (event.key === "Escape") { event.currentTarget.open = false; event.currentTarget.querySelector("summary")?.focus(); } }}
      onClick={(event) => { if ((event.target as HTMLElement).closest(".menu-dropdown button")) event.currentTarget.open = false; }}
    >
      <summary>{label}</summary>
      <div className="menu-dropdown">{children}</div>
    </details>
  );
}
const Item = ({ onClick, keys, disabled, children }: { onClick: () => void; keys?: string; disabled?: boolean; children: ReactNode }) => (
  <button type="button" disabled={disabled} onClick={onClick}><span>{children}</span>{keys && <kbd>{keys}</kbd>}</button>
);

export function TitleBar() {
  const app = useApp();
  const { busy, currentFileName, dirty, grid, lang, selected, selectedAnnotation, setCommandOpen, setDrawer, setLang, setSymbolStyle, setTheme, symbolStyle, t, theme, windowMaximized } = app;
  const flipTheme = () => setTheme(theme === "light" ? "dark" : "light");
  return (
    <header className="titlebar">
      <div className="titlebar-brand" data-tauri-drag-region onDoubleClick={() => void windowToggleMaximize()}>
        <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true"><path d="M1 4.5h18" stroke="var(--ink)" strokeWidth="3" /><path d="M4 4.5L10 18l6-13.5" fill="none" stroke="var(--act)" strokeWidth="3" /></svg>
        VoltEngine
      </div>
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
          {benchmarks.map((name) => <Item key={name} onClick={() => void app.loadBenchmark(name)}>{`Open example ${name}`}</Item>)}
        </Menu>
        <Menu label="Edit">
          <Item onClick={app.undo} keys="Ctrl Z">{t("chrome.undo", "Undo")}</Item>
          <Item onClick={app.redo} keys="Ctrl Y">{t("chrome.redo", "Redo")}</Item>
          <Item onClick={app.removeSelected} disabled={!selected && !selectedAnnotation} keys="Del">Delete</Item>
          <Item onClick={app.rotateSelected} disabled={!selected} keys="R">Rotate symbol</Item>
          <Item onClick={app.addNote}>Add note</Item>
        </Menu>
        <Menu label="View">
          <Item onClick={flipTheme}>{theme === "light" ? "Dark theme" : "Light theme"}</Item>
          <Item onClick={() => setSymbolStyle(symbolStyle === "iec" ? "ieee" : "iec")}>{symbolStyle === "iec" ? "IEEE 315 symbols" : "IEC 60617 symbols"}</Item>
          <Item onClick={() => setLang(lang === "en" ? "bn" : "en")}>{lang === "en" ? "বাংলা" : "English"}</Item>
          <Item onClick={() => void app.autoLayout()} disabled={busy}>Tidy layout</Item>
        </Menu>
        <Menu label="Export">
          <Item onClick={() => void app.downloadSld("svg")}>Drawing (SVG)</Item>
          <Item onClick={() => void app.downloadSld("png")}>Drawing (PNG)</Item>
          <Item onClick={() => void app.downloadSldPdf()} disabled={busy}>Drawing (PDF)</Item>
          <Item onClick={() => void app.exportDxf()} disabled={busy}>Drawing (DXF)</Item>
          <hr />
          <Item onClick={() => void app.exportReportPdf()} disabled={busy}>Compliance report (PDF)</Item>
          <Item onClick={() => void app.downloadDocx()} disabled={busy}>Engineering report (DOCX)</Item>
          <Item onClick={() => void app.exportXlsx()} disabled={busy}>Results (XLSX)</Item>
          <Item onClick={() => void app.exportRaw()} disabled={busy}>PSS/E RAW</Item>
          <hr />
          <Item onClick={() => setDrawer("outputs")}>Costing and all reports…</Item>
        </Menu>
        <Menu label="Tools">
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
      <div className="titlebar-file" data-tauri-drag-region onDoubleClick={() => void windowToggleMaximize()}>
        <b>{grid.name || currentFileName || grid.id}</b><span>{dirty ? "Unsaved changes" : "Saved"}</span>
      </div>
      <button type="button" className="titlebar-search" onClick={() => setCommandOpen(true)} aria-label="Search equipment and commands">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><circle cx="6" cy="6" r="4.2" /><path d="M9.2 9.2L13 13" /></svg>Search<kbd>Ctrl K</kbd>
      </button>
      <button type="button" className="icon-button theme-button" onClick={flipTheme} aria-label="Switch theme" title={theme === "light" ? "Dark theme" : "Light theme"}>
        <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor" /></svg>
      </button>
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
