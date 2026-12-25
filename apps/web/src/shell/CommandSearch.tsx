import { useMemo, useRef, useState } from "react";
import { useApp } from "../app/controller";
import { elementName, palette, records } from "../app/helpers";
import { studyLabel } from "../model/i18n";
import { STUDY_ACTIONS } from "../model/studies";
import { MODES } from "./NavRibbon";

type Command = { name: string; hint: string; run: () => void; disabled?: boolean; selectsEquipment?: boolean };

export function CommandSearch() {
  const { commandOpen } = useApp();
  return commandOpen ? <Dialog /> : null;
}

function Dialog() {
  const app = useApp();
  const { grid, lang, select, setCommandOpen, setDrawer } = app;
  const [query, setQuery] = useState("");
  const [at, setAt] = useState(0);
  const list = useRef<HTMLUListElement>(null);
  const opener = useRef(document.activeElement as HTMLElement | null);
  const close = (restoreFocus = true) => { setCommandOpen(false); if (restoreFocus) opener.current?.focus?.(); };

  const commands: Command[] = [
    ...MODES.map(([id, label]) => ({ name: label, hint: "View", run: () => (id === "lf" || id === "sc" ? app.showPage(id) : app.enterMode(id)) })),
    { name: "Run load flow", hint: "F5", run: () => app.runMode("lf") },
    { name: "Run short circuit", hint: "F6", run: () => app.runMode("sc") },
    { name: "Check coordination", hint: "Study", run: () => app.enterMode("tcc") },
    { name: "Open file", hint: "Ctrl O", run: app.triggerOpen },
    { name: "Save", hint: "Ctrl S", run: () => void app.save(false) },
    { name: "Save as", hint: "Ctrl Shift S", run: () => void app.save(true) },
    { name: "Undo", hint: "Ctrl Z", run: app.undo },
    { name: "Redo", hint: "Ctrl Y", run: app.redo },
    { name: "Add note", hint: "Drawing", run: app.addNote },
    { name: "Place a busbar arrangement", hint: "Drawing", run: app.openArrangementDialog },
    { name: "Tidy layout", hint: "Drawing", run: () => void app.autoLayout() },
    { name: "Switch light or dark theme", hint: "View", run: () => app.setTheme(app.theme === "light" ? "dark" : "light") },
    { name: "Switch IEC or IEEE symbols", hint: "View", run: () => app.setSymbolStyle(app.symbolStyle === "iec" ? "ieee" : "iec") },
    { name: "Export drawing (SVG)", hint: "Export", run: () => void app.downloadSld("svg") },
    { name: "Export drawing (PNG)", hint: "Export", run: () => void app.downloadSld("png") },
    { name: "Export drawing (PDF)", hint: "Export", run: () => void app.downloadSldPdf() },
    { name: "Compliance report (HTML)", hint: "Export", run: () => void app.exportReport() },
    { name: "Compliance report (PDF)", hint: "Export", run: () => void app.exportReportPdf() },
    { name: "Engineering report (DOCX)", hint: "Export", run: () => void app.downloadDocx() },
    { name: "Results workbook (XLSX)", hint: "Export", run: () => void app.exportXlsx() },
    { name: "Export PSS/E RAW", hint: "Export", run: () => void app.exportRaw() },
    { name: "Import PSS/E RAW", hint: "Import", run: () => app.rawInput.current?.click() },
    { name: "Overview", hint: "View", run: () => app.showPage("overview") },
    { name: "Model data", hint: "View", run: () => app.showPage("data") },
    { name: "Activity log", hint: "View", run: () => app.showPage("log") },
    { name: "Bill of materials", hint: "Costing", run: () => app.showPage("bom") },
    { name: "Bill of materials (XLSX)", hint: "Costing", run: () => void app.exportBomFile("xlsx") },
    { name: "Bill of materials (CSV)", hint: "Costing", run: () => void app.exportBomFile("csv") },
    { name: "Project and versions", hint: "Panel", run: () => setDrawer("project") },
    { name: "Standards and catalogue", hint: "Panel", run: () => setDrawer("packs") },
    { name: "Costing and reports", hint: "Panel", run: () => setDrawer("outputs") },
    { name: "AI assistant", hint: "Panel", run: () => setDrawer("ai") },
    { name: "Script", hint: "Panel", run: () => setDrawer("script") },
    { name: "Agent tools (MCP)", hint: "Panel", run: () => setDrawer("mcp") },
    { name: "Commit Git snapshot", hint: "Versions", disabled: !app.projectFolder || app.gitBusy, run: () => void app.gitCommit() },
    { name: "Save to active project scenario", hint: "Project", disabled: !app.voltProjectDir || !app.projectSummary?.active_scenario || app.projectBusy, run: () => void app.saveToActiveScenario() },
    { name: "Create project from this folder", hint: "Project", disabled: !app.voltProjectDir || app.projectBusy, run: () => void app.createProject() },
    ...STUDY_ACTIONS.map((study) => ({ name: studyLabel(study.id, study.label, lang), hint: "Study", run: () => { app.setStudyId(study.id); app.enterMode(study.id === "arc_flash" ? "arc" : "all"); } })),
  ];
  const elements = useMemo<Command[]>(() => palette.flatMap(({ kind, label }) => records(grid, kind).map((element) => ({ name: elementName(element), hint: `${label}, ${element.id}`, selectsEquipment: true, run: () => select(element.id) }))), [grid, select]);
  const needle = query.trim().toLowerCase();
  const usable = commands.filter((command) => !command.disabled);
  const found = (needle ? [...usable, ...elements].filter((item) => `${item.name} ${item.hint}`.toLowerCase().includes(needle)) : usable).slice(0, 60);
  const go = (command?: Command) => {
    if (!command) return;
    const fromSubstationBlock = Boolean(command.selectsEquipment && opener.current?.closest?.(".substation-block"));
    close(!fromSubstationBlock);
    if (fromSubstationBlock) {
      (opener.current?.closest<HTMLElement>(".canvas-wrap") ?? document.querySelector<HTMLElement>(".canvas-wrap"))?.focus?.();
    }
    command.run();
  };
  const move = (step: number) => {
    const next = Math.max(0, Math.min(found.length - 1, at + step));
    setAt(next);
    list.current?.children[next]?.scrollIntoView({ block: "nearest" });
  };

  return (
    <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) close(); }}>
      <div className="command-dialog" role="dialog" aria-modal="true" aria-label="Search equipment and commands">
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls="command-list"
          aria-activedescendant={found.length ? `command-${at}` : undefined}
          aria-label="Search equipment and commands"
          placeholder="Find equipment, a study or a command"
          value={query}
          onChange={(event) => { setQuery(event.target.value); setAt(0); }}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown") { event.preventDefault(); move(1); }
            else if (event.key === "ArrowUp") { event.preventDefault(); move(-1); }
            else if (event.key === "Enter") { event.preventDefault(); go(found[at]); }
            else if (event.key === "Tab") event.preventDefault();
            else if (event.key === "Escape") { event.stopPropagation(); close(); }
          }}
        />
        <ul id="command-list" role="listbox" ref={list}>
          {found.map((item, index) => (
            <li key={`${item.hint}-${item.name}-${index}`} id={`command-${index}`} role="option" aria-selected={index === at} onMouseMove={() => setAt(index)} onClick={() => go(item)}>
              {item.name}<span>{item.hint}</span>
            </li>
          ))}
        </ul>
        {!found.length && <p className="empty">Nothing matches “{query}”.</p>}
      </div>
    </div>
  );
}
