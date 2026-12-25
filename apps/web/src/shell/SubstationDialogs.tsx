import { useMemo, useState } from "react";
import { SymbolIcon } from "../canvas/SymbolIcon";
import { isConnectionPoint, sortBusIdsBarFirst } from "../model/busbarTemplates";
import { suppliedBuses } from "../model/diagrams";
import type { Grid } from "../model/flow";
import {
  areasOf,
  createFromAreas,
  createSubstation,
  setSubstationBuses,
  substationOfBusMap,
} from "../model/substations";
import type { Substation } from "../model/voltgrid";
import { useEditor } from "../store";
import { DiagramDialog } from "./DiagramDialog";

function reachableConnectionPoints(grid: Grid, startBusId: string): string[] {
  const busById = new Map((grid.buses ?? []).map((b) => [b.id, b]));
  const adj = new Map<string, string[]>();
  for (const sw of grid.switches ?? []) {
    if (sw.element_type !== "bus") continue;
    adj.set(sw.bus, [...(adj.get(sw.bus) ?? []), sw.element]);
    adj.set(sw.element, [...(adj.get(sw.element) ?? []), sw.bus]);
  }
  const visited = new Set<string>([startBusId]);
  const queue = [startBusId];
  const out: string[] = [];
  for (let i = 0; i < queue.length; i += 1) {
    for (const next of adj.get(queue[i]) ?? []) {
      if (visited.has(next)) continue;
      visited.add(next);
      const bus = busById.get(next);
      if (bus && isConnectionPoint(bus)) {
        out.push(next);
        queue.push(next);
      }
    }
  }
  return out;
}

/** Tick or untick a bus. A busbar takes along the connection points that belong to it alone. */
export function toggledWithPoints(grid: Grid, ticked: ReadonlySet<string>, id: string): Set<string> {
  const next = new Set(ticked);
  const isBar = !isConnectionPoint((grid.buses ?? []).find((b) => b.id === id) ?? {});
  if (!next.has(id)) {
    next.add(id);
    if (isBar) for (const point of reachableConnectionPoints(grid, id)) next.add(point);
    return next;
  }
  next.delete(id);
  if (isBar) {
    const kept = new Set((grid.buses ?? [])
      .filter((b) => next.has(b.id) && !isConnectionPoint(b))
      .flatMap((b) => reachableConnectionPoints(grid, b.id)));
    for (const point of reachableConnectionPoints(grid, id)) if (!kept.has(point)) next.delete(point);
  }
  return next;
}

export function busSelectionSummary(grid: Grid, ids: Iterable<string>): string {
  const byId = new Map((grid.buses ?? []).map((b) => [b.id, b]));
  let bars = 0;
  let points = 0;
  for (const id of ids) {
    const b = byId.get(id);
    if (b && isConnectionPoint(b)) points += 1;
    else bars += 1;
  }
  const barText = `${bars} ${bars === 1 ? "busbar" : "busbars"}`;
  const pointText = `${points} ${points === 1 ? "connection point" : "connection points"}`;
  if (points === 0) return barText;
  if (bars === 0) return pointText;
  return `${barText}, ${pointText}`;
}

export function AddSubstationsDialog({
  onClose,
  onDone,
  initialMode,
  initialBuses,
}: {
  onClose: () => void;
  onDone?: (createdId?: string) => void;
  initialMode?: "areas" | "supplied" | "choose";
  initialBuses?: string[];
}) {
  const grid = useEditor((state) => state.grid);
  const selectedId = useEditor((state) => state.selectedId);
  const updateGrid = useEditor((state) => state.updateGrid);
  const select = useEditor((state) => state.select);
  const log = useEditor((state) => state.log);

  const areas = useMemo(() => areasOf(grid), [grid]);
  const buses = useMemo(() => {
    const raw = grid.buses ?? [];
    const byId = new Map(raw.map((b) => [b.id, b]));
    return sortBusIdsBarFirst(raw).map((id) => byId.get(id)!);
  }, [grid.buses]);
  const busToSub = useMemo(() => substationOfBusMap(grid), [grid]);
  const freeBuses = useMemo(() => buses.filter((b) => !busToSub.has(b.id)), [buses, busToSub]);

  const defaultMode = initialMode ?? (areas.length > 0 ? "areas" : freeBuses.length > 0 ? "supplied" : "choose");
  const [mode, setMode] = useState<"areas" | "supplied" | "choose">(defaultMode);
  const [checkedZones, setCheckedZones] = useState<Set<string>>(() => new Set(areas.map((a) => a.zone)));

  const defaultBus =
    (selectedId && freeBuses.some((b) => b.id === selectedId)
      ? selectedId
      : freeBuses[0]?.id ?? (selectedId && buses.some((b) => b.id === selectedId) ? selectedId : buses[0]?.id)) ?? "";
  const [bus, setBus] = useState(defaultBus);
  const [includeOwned, setIncludeOwned] = useState(false);
  const defaultName = `Substation ${(grid.substations?.length ?? 0) + 1}`;
  const [name, setName] = useState(defaultName);

  const [query, setQuery] = useState("");
  const [checkedBuses, setCheckedBuses] = useState<Set<string>>(() => new Set(initialBuses ?? []));

  const fedBuses = useMemo(
    () => (mode === "supplied" && bus ? suppliedBuses(grid, bus) : new Set<string>()),
    [bus, grid, mode],
  );
  const { freeFedBuses, ownedFedBuses, suppliedOwnerNames } = useMemo(() => {
    const free: string[] = [];
    const owned: string[] = [];
    const owners: string[] = [];
    const seenOwners = new Set<string>();
    for (const id of fedBuses) {
      const owner = busToSub.get(id);
      if (owner) {
        owned.push(id);
        if (!seenOwners.has(owner.id)) {
          seenOwners.add(owner.id);
          owners.push(owner.name);
        }
      } else {
        free.push(id);
      }
    }
    return { freeFedBuses: free, ownedFedBuses: owned, suppliedOwnerNames: owners };
  }, [busToSub, fedBuses]);

  const suppliedPicked = includeOwned ? [...freeFedBuses, ...ownedFedBuses] : freeFedBuses;

  const { chooseMovingCount, chooseOwnerNames } = useMemo(() => {
    let count = 0;
    const owners: string[] = [];
    const seenOwners = new Set<string>();
    for (const id of checkedBuses) {
      const owner = busToSub.get(id);
      if (owner) {
        count += 1;
        if (!seenOwners.has(owner.id)) {
          seenOwners.add(owner.id);
          owners.push(owner.name);
        }
      }
    }
    return { chooseMovingCount: count, chooseOwnerNames: owners };
  }, [busToSub, checkedBuses]);

  const areaBusCount = useMemo(
    () => areas.filter((a) => checkedZones.has(a.zone)).reduce((sum, a) => sum + a.count, 0),
    [areas, checkedZones],
  );
  const areaIncludedBuses = useMemo(
    () => freeBuses.filter((b) => checkedZones.has((b.zone ?? "").trim())),
    [checkedZones, freeBuses],
  );

  const needle = query.trim().toLowerCase();
  const visibleBuses = useMemo(
    () =>
      buses.filter((b) => {
        if (!needle) return true;
        const owner = busToSub.get(b.id)?.name ?? "";
        return `${b.name ?? ""} ${b.id} ${b.vn_kv} ${owner}`.toLowerCase().includes(needle);
      }),
    [buses, busToSub, needle],
  );

  const movingCount =
    mode === "supplied" && includeOwned ? ownedFedBuses.length : mode === "choose" ? chooseMovingCount : 0;
  const movingOwners =
    mode === "supplied" && includeOwned ? suppliedOwnerNames : mode === "choose" ? chooseOwnerNames : [];

  const canSubmit =
    mode === "areas"
      ? checkedZones.size > 0 && areaBusCount > 0
      : mode === "supplied"
        ? !!bus && suppliedPicked.length > 0
        : true;

  const toggleZone = (zone: string) => {
    setCheckedZones((prev) => {
      const next = new Set(prev);
      if (next.has(zone)) next.delete(zone);
      else next.add(zone);
      return next;
    });
  };

  const toggleBus = (id: string) => {
    setCheckedBuses((prev) => {
      return toggledWithPoints(grid, prev, id);
    });
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!canSubmit) return;
    if (mode === "areas") {
      const next = createFromAreas(grid, [...checkedZones]);
      if (next !== grid) {
        const addedCount = (next.substations?.length ?? 0) - (grid.substations?.length ?? 0);
        updateGrid(() => next);
        useEditor.setState((s) => ({ revision: s.revision + 1 }));
        log("info", `Created ${addedCount} ${addedCount === 1 ? "substation" : "substations"} from area names.`);
      }
      onDone?.();
      onClose();
      return;
    }

    const picked = mode === "supplied" ? suppliedPicked : [...checkedBuses];
    const created = createSubstation(grid, name.trim() || defaultName, picked);
    updateGrid(() => created.grid);
    useEditor.setState((s) => ({ revision: s.revision + 1 }));
    select(created.id);
    const createdName = created.grid.substations?.find((s) => s.id === created.id)?.name ?? created.id;
    log("info", `Substation ${createdName} created.`);
    onDone?.(created.id);
    onClose();
  };

  return (
    <DiagramDialog
      title="Add substations"
      className="diagram-dialog diagram-add-dialog"
      onClose={onClose}
      onSubmit={handleSubmit}
      footer={
        <>
          <span className="substation-dialog-count">
            {`${busSelectionSummary(grid, mode === "areas" ? areaIncludedBuses.map((b) => b.id) : mode === "supplied" ? suppliedPicked : checkedBuses)} will be included`}
            {movingCount > 0 ? ` (${movingCount} will move from ${movingOwners.join(", ")})` : ""}
          </span>
          <button type="button" className="toolbar-btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="primary-button" disabled={!canSubmit}>
            Create
          </button>
        </>
      }
    >
      <fieldset className="diagram-start-group">
        <legend>Create from</legend>
        {areas.length > 0 && (
          <label className="diagram-radio">
            <input
              type="radio"
              name="substation-mode"
              checked={mode === "areas"}
              onChange={() => setMode("areas")}
            />
            <span>From area names</span>
          </label>
        )}
        <label className="diagram-radio">
          <input
            type="radio"
            name="substation-mode"
            checked={mode === "supplied"}
            disabled={!buses.length}
            onChange={() => setMode("supplied")}
          />
          <span>A busbar and what it feeds</span>
        </label>
        <label className="diagram-radio">
          <input
            type="radio"
            name="substation-mode"
            checked={mode === "choose"}
            onChange={() => setMode("choose")}
          />
          <span>Choose busbars</span>
        </label>
      </fieldset>

      {mode === "areas" && areas.length > 0 && (
        <div className="diagram-checklist" role="group" aria-label="Area names">
          {areas.map((area) => (
            <label key={area.zone} className="diagram-check-row">
              <input
                type="checkbox"
                checked={checkedZones.has(area.zone)}
                onChange={() => toggleZone(area.zone)}
              />
              <span className="n">{area.zone}</span>
              <span className="meta">
                {busSelectionSummary(grid, freeBuses.filter((b) => (b.zone ?? "").trim() === area.zone).map((b) => b.id))}
              </span>
            </label>
          ))}
        </div>
      )}

      {mode !== "areas" && (
        <label className="tr-field">
          <span>Name</span>
          <input
            type="text"
            maxLength={128}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
      )}

      {mode === "supplied" && buses.length > 0 && (
        <>
          <label className="tr-field">
            <span>Busbar</span>
            <select
              aria-label="Busbar"
              value={bus}
              onChange={(event) => {
                setBus(event.target.value);
                setIncludeOwned(false);
              }}
            >
              {buses.map((item) => {
                const owner = busToSub.get(item.id);
                return (
                  <option key={item.id} value={item.id}>
                    {item.name || item.id} ({item.vn_kv} kV){owner ? ` · in ${owner.name}` : ""}
                  </option>
                );
              })}
            </select>
          </label>
          {ownedFedBuses.length > 0 && (
            <label className="diagram-radio">
              <input
                type="checkbox"
                checked={includeOwned}
                onChange={(event) => setIncludeOwned(event.target.checked)}
              />
              <span>
                {busSelectionSummary(grid, ownedFedBuses)} already in{" "}
                {suppliedOwnerNames.join(", ")} will move
              </span>
            </label>
          )}
        </>
      )}

      {mode === "choose" && (
        <>
          <input
            type="search"
            placeholder="Filter busbars"
            aria-label="Filter busbars"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <div className="diagram-checklist" role="group" aria-label="Available busbars">
            {visibleBuses.map((b) => {
              const owner = busToSub.get(b.id);
              return (
                <label key={b.id} className="diagram-check-row">
                  <input
                    type="checkbox"
                    checked={checkedBuses.has(b.id)}
                    onChange={() => toggleBus(b.id)}
                  />
                  <SymbolIcon kind="bus" size={16} />
                  <span className="n">{b.name || b.id}</span>
                  <span className="meta">
                    {isConnectionPoint(b) ? "Connection point · " : ""}{b.vn_kv} kV{owner ? ` · in ${owner.name}` : ""}
                  </span>
                </label>
              );
            })}
            {!visibleBuses.length && (
              <p className="empty">{buses.length ? "Nothing matches this filter." : "No busbars in this network yet."}</p>
            )}
          </div>
        </>
      )}
    </DiagramDialog>
  );
}

export function EditSubstationBusesDialog({
  substation,
  onClose,
}: {
  substation: Substation;
  onClose: () => void;
}) {
  const grid = useEditor((state) => state.grid);
  const updateGrid = useEditor((state) => state.updateGrid);
  const log = useEditor((state) => state.log);
  const buses = useMemo(() => {
    const raw = grid.buses ?? [];
    const byId = new Map(raw.map((b) => [b.id, b]));
    return sortBusIdsBarFirst(raw).map((id) => byId.get(id)!);
  }, [grid.buses]);
  const busToSub = useMemo(() => substationOfBusMap(grid), [grid]);

  const [query, setQuery] = useState("");
  const [checked, setChecked] = useState<Set<string>>(() => new Set(substation.buses ?? []));

  const needle = query.trim().toLowerCase();
  const visible = useMemo(
    () =>
      buses.filter((b) => {
        if (!needle) return true;
        const owner = busToSub.get(b.id);
        const ownerText = owner && owner.id !== substation.id ? owner.name : "";
        return `${b.name ?? ""} ${b.id} ${b.vn_kv} ${ownerText}`.toLowerCase().includes(needle);
      }),
    [buses, busToSub, needle, substation.id],
  );

  const toggle = (id: string) => {
    setChecked((prev) => {
      return toggledWithPoints(grid, prev, id);
    });
  };

  return (
    <DiagramDialog
      title={`Edit busbars — ${substation.name}`}
      className="diagram-dialog diagram-add-dialog"
      onClose={onClose}
      onSubmit={(event) => {
        event.preventDefault();
        updateGrid((model) => setSubstationBuses(model, substation.id, [...checked]));
        log("info", `Updated busbars for ${substation.name}.`);
        onClose();
      }}
      footer={
        <>
          <span className="substation-dialog-count">
            {busSelectionSummary(grid, checked)} will be included
          </span>
          <button type="button" className="toolbar-btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="primary-button">
            Save
          </button>
        </>
      }
    >
      <input
        type="search"
        autoFocus
        placeholder="Filter busbars"
        aria-label="Filter busbars"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      <div className="diagram-checklist" role="group" aria-label="Busbars">
        {visible.map((b) => {
          const owner = busToSub.get(b.id);
          const otherOwner = owner && owner.id !== substation.id ? owner : null;
          return (
            <label key={b.id} className="diagram-check-row">
              <input
                type="checkbox"
                checked={checked.has(b.id)}
                onChange={() => toggle(b.id)}
              />
              <SymbolIcon kind="bus" size={16} />
              <span className="n">{b.name || b.id}</span>
              <span className="meta">
                {isConnectionPoint(b) ? "Connection point · " : ""}{b.vn_kv} kV{otherOwner ? ` · in ${otherOwner.name}` : ""}
              </span>
            </label>
          );
        })}
        {!visible.length && <p className="empty">Nothing matches this filter.</p>}
      </div>
    </DiagramDialog>
  );
}
