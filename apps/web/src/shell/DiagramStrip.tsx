import { useEffect, useId, useMemo, useRef, useState, type FormEventHandler, type ReactNode } from "react";
import { SymbolIcon } from "../canvas/SymbolIcon";
import {
  addToDiagram,
  createDiagram,
  deleteDiagram,
  missingFrom,
  renameDiagram,
  type DiagramStart,
} from "../model/diagrams";
import type { ElementKind } from "../model/flow";
import { useEditor } from "../store";

type DialogKind =
  | { kind: "new" }
  | { kind: "rename"; diagramId: string; currentName: string }
  | { kind: "add"; diagramId: string };

const KIND_LABELS: Record<ElementKind, string> = {
  bus: "Busbar",
  external_grid: "Grid",
  transformer: "Transformer",
  transformer3w: "3W transformer",
  motor: "Motor",
  line: "Line",
  load: "Load",
  pv: "Solar PV",
  generator: "Generator",
  storage: "Battery",
  shunt: "Capacitor bank",
  switch: "Breaker",
};

function isBlockedBrowserShortcut(event: React.KeyboardEvent): boolean {
  if (event.key === "F5") return true;
  if (!(event.ctrlKey || event.metaKey)) return false;
  const key = event.key.toLowerCase();
  return key === "s" || key === "o" || key === "k";
}

export function DiagramStrip() {
  const grid = useEditor((state) => state.grid);
  const activeDiagram = useEditor((state) => state.activeDiagram);
  const setActiveDiagram = useEditor((state) => state.setActiveDiagram);
  const selectedId = useEditor((state) => state.selectedId);
  const updateGrid = useEditor((state) => state.updateGrid);
  const log = useEditor((state) => state.log);

  const diagrams = grid.diagrams ?? [];
  const [dialog, setDialog] = useState<DialogKind | null>(null);
  const [menuAt, setMenuAt] = useState<{ id: string; top: number; left: number } | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const tabsRef = useRef<HTMLDivElement>(null);
  const addBtnRef = useRef<HTMLButtonElement>(null);
  const menuTriggerRefs = useRef(new Map<string, HTMLButtonElement>());

  const focusTrigger = (diagramId?: string | null) => {
    const button = diagramId ? menuTriggerRefs.current.get(diagramId) : null;
    (button ?? addBtnRef.current)?.focus();
  };

  useEffect(() => {
    const container = tabsRef.current;
    if (!container) return;
    const activeTab = container.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
    const target = activeTab?.closest<HTMLElement>(".diagram-tab-wrap") ?? activeTab;
    target?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [activeDiagram, diagrams.length]);

  useEffect(() => {
    if (!menuAt) return;
    menuRef.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
    const onMouseDown = (event: MouseEvent) => {
      const target = event.target as HTMLElement;
      if (menuRef.current?.contains(target) || target.closest("[data-diagram-menu-trigger]")) return;
      setMenuAt(null);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        const id = menuAt.id;
        setMenuAt(null);
        focusTrigger(id);
      }
    };
    window.addEventListener("mousedown", onMouseDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("mousedown", onMouseDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [menuAt]);

  useEffect(() => {
    if (menuAt && menuAt.id !== activeDiagram) setMenuAt(null);
  }, [activeDiagram, menuAt]);

  const activeDiagramObj = activeDiagram ? diagrams.find((item) => item.id === activeDiagram) ?? null : null;

  const openMenu = (diagramId: string, button: HTMLButtonElement) => {
    if (menuAt?.id === diagramId) {
      setMenuAt(null);
      return;
    }
    const rect = button.getBoundingClientRect();
    setMenuAt({ id: diagramId, top: rect.bottom + 4, left: Math.max(8, Math.min(rect.left, window.innerWidth - 190)) });
  };

  const handleMenuKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    event.stopPropagation();
    event.nativeEvent.stopPropagation();
    if (isBlockedBrowserShortcut(event)) {
      event.preventDefault();
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      const id = menuAt?.id;
      setMenuAt(null);
      focusTrigger(id);
      return;
    }
    const items = [...(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not(:disabled)') ?? [])];
    if (!items.length) return;
    const index = items.indexOf(document.activeElement as HTMLButtonElement);
    let nextIndex = -1;
    if (event.key === "ArrowDown") nextIndex = index < 0 ? 0 : (index + 1) % items.length;
    else if (event.key === "ArrowUp") nextIndex = index <= 0 ? items.length - 1 : index - 1;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = items.length - 1;
    if (nextIndex >= 0) {
      event.preventDefault();
      items[nextIndex].focus();
    }
  };

  const closeDialog = (diagramId?: string | null) => {
    setDialog(null);
    focusTrigger(diagramId);
  };

  const handleCopy = (diagramId: string, name: string) => {
    setMenuAt(null);
    const created = createDiagram(grid, name, { kind: "copy", of: diagramId }, activeDiagram);
    updateGrid(() => created.grid);
    setActiveDiagram(created.id);
    const copiedName = created.grid.diagrams?.find((item) => item.id === created.id)?.name ?? created.id;
    log("info", `Diagram ${copiedName} created.`);
    requestAnimationFrame(() => focusTrigger(created.id));
  };

  const handleDelete = (diagramId: string, name: string) => {
    setMenuAt(null);
    updateGrid((model) => deleteDiagram(model, diagramId));
    log("info", `Diagram ${name} deleted. Its equipment is still in the network.`);
    addBtnRef.current?.focus();
  };

  return (
    <>
      <nav className="diagram-strip" aria-label="Diagrams">
        <div
          ref={tabsRef}
          className="diagram-tabs"
          role="tablist"
          aria-label="Diagram sheets"
          onWheel={(event) => {
            if (event.deltaY && !event.deltaX && event.currentTarget.scrollWidth > event.currentTarget.clientWidth) {
              event.currentTarget.scrollLeft += event.deltaY;
            }
          }}
        >
          <button
            type="button"
            role="tab"
            className="diagram-tab"
            title="Whole network"
            aria-selected={activeDiagram === null}
            onClick={() => setActiveDiagram(null)}
          >
            Whole network
          </button>
          {diagrams.map((diagram) => {
            const active = diagram.id === activeDiagram;
            return (
              <span key={diagram.id} className={`diagram-tab-wrap${active ? " active" : ""}`}>
                <button
                  type="button"
                  role="tab"
                  className="diagram-tab"
                  title={diagram.name}
                  aria-selected={active}
                  onClick={() => setActiveDiagram(diagram.id)}
                >
                  {diagram.name}
                </button>
                {active && (
                  <button
                    ref={(el) => {
                      if (el) menuTriggerRefs.current.set(diagram.id, el);
                      else menuTriggerRefs.current.delete(diagram.id);
                    }}
                    type="button"
                    className="diagram-menu-btn"
                    data-diagram-menu-trigger={diagram.id}
                    aria-label={`Diagram ${diagram.name} actions`}
                    aria-haspopup="menu"
                    aria-expanded={menuAt?.id === diagram.id}
                    title="Diagram actions"
                    onClick={(event) => openMenu(diagram.id, event.currentTarget)}
                  >
                    <svg width="12" height="12" viewBox="0 0 12 12" fill="currentColor" aria-hidden="true">
                      <circle cx="6" cy="2.5" r="1" />
                      <circle cx="6" cy="6" r="1" />
                      <circle cx="6" cy="9.5" r="1" />
                    </svg>
                  </button>
                )}
              </span>
            );
          })}
        </div>
        <button
          ref={addBtnRef}
          type="button"
          className="diagram-add"
          aria-label="New diagram"
          title="New diagram"
          onClick={() => setDialog({ kind: "new" })}
        >
          +
        </button>
      </nav>

      {menuAt && activeDiagramObj && menuAt.id === activeDiagramObj.id && (
        <div
          ref={menuRef}
          className="menu-dropdown diagram-dropdown"
          role="menu"
          aria-label={`Actions for ${activeDiagramObj.name}`}
          style={{ top: menuAt.top, left: menuAt.left }}
          onKeyDown={handleMenuKeyDown}
        >
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setMenuAt(null);
              setDialog({ kind: "rename", diagramId: activeDiagramObj.id, currentName: activeDiagramObj.name });
            }}
          >
            Rename
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => handleCopy(activeDiagramObj.id, activeDiagramObj.name)}
          >
            Copy
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setMenuAt(null);
              setDialog({ kind: "add", diagramId: activeDiagramObj.id });
            }}
          >
            Add equipment
          </button>
          <hr />
          <button
            type="button"
            role="menuitem"
            className="danger-button"
            onClick={() => handleDelete(activeDiagramObj.id, activeDiagramObj.name)}
          >
            Delete diagram
          </button>
        </div>
      )}

      {dialog?.kind === "new" && (
        <NewDiagramDialog
          selectedId={selectedId}
          activeDiagram={activeDiagram}
          onClose={() => closeDialog(null)}
          onCreate={(name, start) => {
            const created = createDiagram(grid, name, start, activeDiagram);
            updateGrid(() => created.grid);
            setActiveDiagram(created.id);
            const finalName = created.grid.diagrams?.find((item) => item.id === created.id)?.name ?? name;
            log("info", `Diagram ${finalName} created.`);
            closeDialog(null);
            requestAnimationFrame(() => focusTrigger(created.id));
          }}
        />
      )}

      {dialog?.kind === "rename" && (
        <RenameDiagramDialog
          currentName={dialog.currentName}
          onClose={() => closeDialog(dialog.diagramId)}
          onRename={(nextName) => {
            updateGrid((model) => renameDiagram(model, dialog.diagramId, nextName));
            closeDialog(dialog.diagramId);
          }}
        />
      )}

      {dialog?.kind === "add" && (
        <AddEquipmentDialog
          diagramId={dialog.diagramId}
          onClose={() => closeDialog(dialog.diagramId)}
          onAdd={(ids, withAttached) => {
            let changed = false;
            updateGrid((model) => {
              const next = addToDiagram(model, dialog.diagramId, ids, withAttached);
              changed = next !== model;
              return next;
            });
            if (changed) useEditor.setState((state) => ({ revision: state.revision + 1 }));
            closeDialog(dialog.diagramId);
          }}
        />
      )}
    </>
  );
}

function DiagramDialog({
  title,
  className = "diagram-dialog",
  onClose,
  onSubmit,
  footer,
  children,
}: {
  title: string;
  className?: string;
  onClose: () => void;
  onSubmit: FormEventHandler<HTMLFormElement>;
  footer: ReactNode;
  children: ReactNode;
}) {
  const titleId = useId();
  const dialogRef = useRef<HTMLFormElement>(null);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    event.stopPropagation();
    event.nativeEvent.stopPropagation();
    if (isBlockedBrowserShortcut(event)) {
      event.preventDefault();
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key === "Tab" && dialogRef.current) {
      const focusables = [
        ...dialogRef.current.querySelectorAll<HTMLElement>(
          'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ].filter((el) => el.offsetParent !== null || el === document.activeElement);
      if (!focusables.length) {
        event.preventDefault();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (event.shiftKey) {
        if (
          document.activeElement === first ||
          document.activeElement === dialogRef.current ||
          !dialogRef.current.contains(document.activeElement)
        ) {
          event.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last || !dialogRef.current.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }
  };

  return (
    <div
      className="modal-backdrop tr-backdrop"
      onMouseDown={(event) => {
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        onClose();
      }}
      onKeyDown={handleKeyDown}
    >
      <form
        ref={dialogRef}
        className={className}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onSubmit={onSubmit}
      >
        <header className="diagram-dialog-head">
          <h2 id={titleId}>{title}</h2>
        </header>
        <div className="diagram-dialog-body">{children}</div>
        <footer className="tr-foot">{footer}</footer>
      </form>
    </div>
  );
}

function NewDiagramDialog({
  selectedId,
  activeDiagram,
  onClose,
  onCreate,
}: {
  selectedId: string | null;
  activeDiagram: string | null;
  onClose: () => void;
  onCreate: (name: string, start: DiagramStart) => void;
}) {
  const grid = useEditor((state) => state.grid);
  const buses = grid.buses ?? [];
  const defaultBus = (selectedId && buses.some((bus) => bus.id === selectedId) ? selectedId : buses[0]?.id) ?? "";
  const defaultName = `Diagram ${(grid.diagrams?.length ?? 0) + 1}`;
  const [name, setName] = useState(defaultName);
  const [mode, setMode] = useState<"supplied" | "copy" | "empty">(buses.length ? "supplied" : "empty");
  const [bus, setBus] = useState(defaultBus);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const start: DiagramStart =
      mode === "supplied" && bus
        ? { kind: "supplied", bus }
        : mode === "copy"
          ? { kind: "copy", of: activeDiagram }
          : { kind: "empty" };
    onCreate(name.trim() || defaultName, start);
  };

  return (
    <DiagramDialog
      title="New diagram"
      onClose={onClose}
      onSubmit={submit}
      footer={
        <>
          <button type="button" className="toolbar-btn" onClick={onClose}>Cancel</button>
          <button type="submit" className="primary-button">Create</button>
        </>
      }
    >
      <label className="tr-field">
        <span>Name</span>
        <input
          type="text"
          autoFocus
          maxLength={128}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <fieldset className="diagram-start-group">
        <legend>Start with</legend>
        <label className="diagram-radio">
          <input
            type="radio"
            name="diagram-start"
            checked={mode === "supplied"}
            disabled={!buses.length}
            onChange={() => setMode("supplied")}
          />
          <span>One busbar and everything fed only through it</span>
        </label>
        {mode === "supplied" && buses.length > 0 && (
          <label className="tr-field diagram-bus-select">
            <span>Busbar</span>
            <select aria-label="Busbar" value={bus} onChange={(event) => setBus(event.target.value)}>
              {buses.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name || item.id} ({item.vn_kv} kV)
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="diagram-radio">
          <input
            type="radio"
            name="diagram-start"
            checked={mode === "copy"}
            onChange={() => setMode("copy")}
          />
          <span>A copy of the diagram on screen</span>
        </label>
        <label className="diagram-radio">
          <input
            type="radio"
            name="diagram-start"
            checked={mode === "empty"}
            onChange={() => setMode("empty")}
          />
          <span>Nothing</span>
        </label>
      </fieldset>
    </DiagramDialog>
  );
}

function RenameDiagramDialog({
  currentName,
  onClose,
  onRename,
}: {
  currentName: string;
  onClose: () => void;
  onRename: (name: string) => void;
}) {
  const [name, setName] = useState(currentName);
  return (
    <DiagramDialog
      title="Rename diagram"
      onClose={onClose}
      onSubmit={(event) => {
        event.preventDefault();
        if (name.trim()) onRename(name.trim());
      }}
      footer={
        <>
          <button type="button" className="toolbar-btn" onClick={onClose}>Cancel</button>
          <button type="submit" className="primary-button" disabled={!name.trim()}>Save</button>
        </>
      }
    >
      <label className="tr-field">
        <span>Name</span>
        <input
          type="text"
          autoFocus
          maxLength={128}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
    </DiagramDialog>
  );
}

function AddEquipmentDialog({
  diagramId,
  onClose,
  onAdd,
}: {
  diagramId: string;
  onClose: () => void;
  onAdd: (ids: string[], withAttached: boolean) => void;
}) {
  const grid = useEditor((state) => state.grid);
  const diagram = grid.diagrams?.find((item) => item.id === diagramId);
  const [query, setQuery] = useState("");
  const [checked, setChecked] = useState<Set<string>>(new Set());
  const [withAttached, setWithAttached] = useState(true);

  const { missingItems, missingBuses } = useMemo(() => {
    const onDiagram = new Set((diagram?.items ?? []).map((item) => item.id));
    const items = missingFrom(grid, diagramId).items.map((item) => ({
      id: item.id,
      kind: item.kind,
      name: item.name,
      detail: KIND_LABELS[item.kind],
    }));
    const buses = (grid.buses ?? [])
      .filter((bus) => !onDiagram.has(bus.id))
      .map((bus) => ({ id: bus.id, kind: "bus" as ElementKind, name: bus.name || bus.id, detail: `${bus.vn_kv} kV` }));
    return { missingItems: items, missingBuses: buses };
  }, [diagram?.items, diagramId, grid]);

  const needle = query.trim().toLowerCase();
  const matches = (item: { name: string; id: string; detail: string }) =>
    !needle || `${item.name} ${item.id} ${item.detail}`.toLowerCase().includes(needle);
  const visibleItems = useMemo(() => missingItems.filter(matches), [missingItems, needle]);
  const visibleBuses = useMemo(() => missingBuses.filter(matches), [missingBuses, needle]);
  const hasAnyCandidates = missingItems.length > 0 || missingBuses.length > 0;
  const hasAnyVisible = visibleItems.length > 0 || visibleBuses.length > 0;

  const toggle = (id: string) => {
    setChecked((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const renderRow = (item: { id: string; kind: ElementKind; name: string; detail: string }) => (
    <label key={item.id} className="diagram-check-row">
      <input
        type="checkbox"
        checked={checked.has(item.id)}
        onChange={() => toggle(item.id)}
      />
      <SymbolIcon kind={item.kind} size={16} />
      <span className="n">{item.name}</span>
      <span className="meta">{item.detail}</span>
    </label>
  );

  return (
    <DiagramDialog
      title={`Add equipment to ${diagram?.name ?? "diagram"}`}
      className="diagram-dialog diagram-add-dialog"
      onClose={onClose}
      onSubmit={(event) => {
        event.preventDefault();
        if (checked.size > 0) onAdd([...checked], withAttached);
      }}
      footer={
        <>
          <button type="button" className="toolbar-btn" onClick={onClose}>Cancel</button>
          <button type="submit" className="primary-button" disabled={checked.size === 0}>Add</button>
        </>
      }
    >
      <input
        type="search"
        autoFocus
        placeholder="Filter equipment"
        aria-label="Filter equipment"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      <div className="diagram-checklist" role="group" aria-label="Available equipment">
        {visibleItems.length > 0 && (
          <>
            <div className="diagram-check-heading">Connected but not shown</div>
            {visibleItems.map(renderRow)}
          </>
        )}
        {visibleBuses.length > 0 && (
          <>
            <div className="diagram-check-heading">Busbars</div>
            {visibleBuses.map(renderRow)}
          </>
        )}
        {!hasAnyVisible && (
          <p className="empty">
            {hasAnyCandidates ? "Nothing matches this filter." : "All busbars and connected items are already on this diagram."}
          </p>
        )}
      </div>
      <label className="diagram-radio">
        <input
          type="checkbox"
          checked={withAttached}
          onChange={(event) => setWithAttached(event.target.checked)}
        />
        <span>Include what is connected to them</span>
      </label>
    </DiagramDialog>
  );
}
