import { useEffect, useRef, useState, type ReactNode } from "react";
import { useApp } from "../app/controller";
import { useEditor } from "../store";
import { elementName, palette, records, updateProperty, type PropertySpec } from "../app/helpers";
import { SymbolIcon } from "../canvas/SymbolIcon";
import { modelKey } from "../model/modelKey";
import { arcClearingInfo, arcTone, breakerDuty, fixed, power, switchFault, volts } from "../model/annotate";
import { isConnectionPoint } from "../model/busbarTemplates";
import { checkPair, circuitsAtBusGroup, relayPickup, relayTms } from "../model/coordination";
import type { ElementKind, Grid } from "../model/flow";
import { TYPICAL_GENERATOR } from "../model/place";
import type { Bus, Generator, Substation, Switch } from "../model/voltgrid";
import { studyLabel } from "../model/i18n";
import { loadingTone, voltageTone } from "../model/results";
import { STUDY_ACTIONS, type StudyActionId } from "../model/studies";
import { renameSubstation, substationStatus, voltagesOf, type OverviewBlock } from "../model/substations";
import { RELAY_CURVES } from "../model/tcc";
import { AndesPanel, DynScenariosPanel, LineConstantsPanel } from "../panels/StudiesPanel";
import { Meter, VoltageBand } from "./Gauges";
import { AddSubstationsDialog, EditSubstationBusesDialog } from "./SubstationDialogs";
import { Fact } from "./editor/Fact";
import { hasEditor } from "./editor/kinds";
import { Icon } from "./icons";
import { useNotes } from "./useNotes";

const KIND = Object.fromEntries(palette.map(({ kind, label }) => [kind, label])) as Record<ElementKind, string>;
const Megafact = ({ label, mega, base }: { label: string; mega: number | null | undefined; base: "W" | "var" | "VA" }) => {
  if (mega == null || !Number.isFinite(mega)) return null;
  const p = power(mega, base);
  return <Fact label={label} value={p.value} unit={p.unit} />;
};

/** Edits locally and saves on Enter or on leaving the field, so one change is one undo step. */
function Field({ label, unit, value, numeric, onSave }: { label: string; unit?: string; value: string; numeric?: boolean; onSave: (value: string) => void }) {
  const [text, setText] = useState(value);
  const dropped = useRef(false);
  useEffect(() => setText(value), [value]);
  const commit = () => {
    if (dropped.current) { dropped.current = false; return; }
    if (text === value) return;
    if (numeric && (text.trim() === "" || !Number.isFinite(Number(text)))) { setText(value); return; }
    onSave(text);
    setText(value); // a refused value goes back; an accepted one arrives as the new value
  };
  return (
    <label className="property-field"><span>{label}</span>
      <span className="input-unit"><input inputMode={numeric ? "decimal" : undefined} value={text} onChange={(event) => setText(event.target.value)} onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === "F5") { event.currentTarget.blur(); if (event.key === "Enter") event.currentTarget.focus(); }
          if (event.key === "Escape") { dropped.current = true; setText(value); event.currentTarget.blur(); }
        }} />{unit && <small>{unit}</small>}</span>
    </label>
  );
}
function Choice({ label, value, options, onSave }: { label: string; value: string; options: string[][]; onSave: (value: string) => void }) {
  return <label className="property-field"><span>{label}</span><select value={value} onChange={(event) => onSave(event.target.value)}>{options.map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>;
}

const CHOICES: Partial<Record<ElementKind, Record<string, string[][]>>> = {
  motor: { kind: [["induction", "Induction"], ["synchronous", "Synchronous"]] },
  switch: {
    kind: [["CB", "Circuit breaker"], ["LBS", "Load-break switch"], ["DS", "Disconnector"], ["FUSE", "Fuse"]],
    instrument: [["", "None"], ["CT", "Current transformer"], ["PT", "Voltage transformer"]],
    closed: [["true", "Closed"], ["false", "Open"]],
  },
  load: { phases: [["abc", "Three-phase"], ["a", "Phase A"], ["b", "Phase B"], ["c", "Phase C"], ["ab", "Phases A and B"], ["bc", "Phases B and C"], ["ca", "Phases C and A"]] },
};
const TEXT_KEYS = new Set(["name", "element"]);
const BUS_KEYS = new Set(["bus", "from_bus", "to_bus", "hv_bus", "mv_bus", "lv_bus"]);
const PHASE_KEYS = /^(phases|[pq]_[abc]_)/;

export function Inspector() {
  const { grid, mode, relays, selected, selectedAnnotation, selectedId, selectedSubstation, selectedUngrouped, showPage } = useApp();
  const workspace = useEditor((state) => state.workspace);
  const collapsePanel = useEditor((state) => state.collapsePanel);
  const relay = mode === "tcc" ? relays.find((item) => item.id === selectedId) : undefined;
  const collapsedRight = workspace.collapsed.right;
  return (
    <aside className="right-panel" aria-label="Properties">
      <header className="properties-head"><h2>Properties</h2>
        <button type="button" className="icon-button outlined" aria-label="Edit in the data table" title="Edit in the data table" onClick={() => showPage("data")}><Icon name="list" size={14} /></button>
        <button type="button" className="icon-button" aria-label={collapsedRight ? "Expand right panel" : "Collapse right panel"} title={collapsedRight ? "Expand right panel" : "Collapse right panel"} onClick={() => collapsePanel("right", !collapsedRight)}>
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">{collapsedRight ? <polyline points="10 4 6 8 10 12" /> : <polyline points="4 4 8 8 4 12" />}</svg>
        </button>
      </header>
      {mode === "all" ? <StudySettings />
        : relay ? <RelaySettings key={relay.id} />
        : selectedSubstation ? <SubstationSettings key={selectedSubstation.id} substation={selectedSubstation} />
        : selectedUngrouped ? <UngroupedBlockSettings key={selectedUngrouped.id} block={selectedUngrouped} />
        : selectedAnnotation ? <NoteSettings key={selectedAnnotation.id} />
        : selected ? <ElementSettings key={selected.element.id} />
        : <div className="empty">{mode === "tcc" ? "Select a curve or a device to change its settings." : (grid.buses?.length ? "Select equipment on the drawing, in the list or in the table." : "Place a busbar to start the drawing.")}</div>}
    </aside>
  );
}

const SUB_TONES = {
  critical: ["red", "Critical"],
  warning: ["amber", "Warning"],
  ok: ["", "Within limits"],
  stale: ["amber", "Out of date"],
  unchecked: ["muted", "Not checked"],
  off: ["muted", "Off"],
} as const;

function busCountsText(grid: Grid, busIds: string[] | undefined): string {
  const byId = new Map((grid.buses ?? []).map((b) => [b.id, b]));
  let bars = 0;
  let points = 0;
  for (const id of busIds ?? []) {
    const bus = byId.get(id);
    if (!bus) continue;
    if (isConnectionPoint(bus)) points += 1;
    else bars += 1;
  }
  if (points === 0) return String(bars);
  return `${bars} ${bars === 1 ? "busbar" : "busbars"}, ${points} ${points === 1 ? "connection point" : "connection points"}`;
}

function SubstationSettings({ substation }: { substation: Substation }) {
  const { grid, mode, openSubstationView, overlays, ungroupSubstation, updateGrid } = useApp();
  const [editingBuses, setEditingBuses] = useState(false);
  const busCountText = busCountsText(grid, substation.buses);
  const voltages = voltagesOf(grid, substation);
  const status = substationStatus(grid, overlays, mode, substation);
  const [chipTone, chipLabel] = SUB_TONES[status.kind];

  return <>
    <header className="selected-card">
      <h2>{substation.name}</h2>
      <span className={`chip ${chipTone}`}>{chipLabel}</span>
    </header>
    <div className="facts">
      <Fact label="Voltages" value={voltages || "None"} />
      <Fact label="Busbars" value={busCountText} />
      <Fact label="Status" value={status.text} />
    </div>
    <div className="panel-head">Settings</div>
    <Field
      label="Name"
      value={substation.name}
      onSave={(name) => updateGrid((model) => renameSubstation(model, substation.id, name))}
    />
    {status.problems.length > 0 && (
      <>
        <div className="panel-head">Problems<span>{status.problems.length}</span></div>
        {status.problems.map((problem) => (
          <button
            key={`${problem.kind}:${problem.quantity}:${problem.elementId}`}
            type="button"
            className="tree-row"
            onClick={() => openSubstationView(substation.id, problem.elementId)}
          >
            <span className={`dot ${problem.kind === "critical" ? "red" : "amber"}`} aria-hidden="true" />
            <span className="n">{problem.text}</span>
          </button>
        ))}
      </>
    )}
    <div className="property-actions">
      <button type="button" className="primary-button" onClick={() => openSubstationView(substation.id)}>Open</button>
      <button type="button" className="toolbar-btn" onClick={() => setEditingBuses(true)}>Edit busbars</button>
      <button type="button" className="danger-button" onClick={() => ungroupSubstation(substation.id)}>Remove grouping</button>
    </div>
    <p className="empty">Equipment and diagrams stay in the network.</p>
    {editingBuses && <EditSubstationBusesDialog substation={substation} onClose={() => setEditingBuses(false)} />}
  </>;
}

function UngroupedBlockSettings({ block }: { block: OverviewBlock }) {
  const { grid, mode, overlays, showInWholeNetwork } = useApp();
  const faultBus = useEditor((state) => state.faultBus);
  const [makingSub, setMakingSub] = useState(false);
  const validBusIds = new Set((grid.buses ?? []).map((b) => b.id));
  const busCountText = busCountsText(grid, block.buses);
  const voltages = voltagesOf(grid, block);
  const status = substationStatus(grid, overlays, mode, block);
  const [chipTone, chipLabel] = SUB_TONES[status.kind];
  const activeFault =
    mode === "sc"
      ? (faultBus && validBusIds.has(faultBus) ? faultBus : grid.buses?.[0]?.id ?? null)
      : faultBus;
  const targetBus = activeFault && block.buses?.includes(activeFault) ? activeFault : block.buses?.[0];

  return <>
    <header className="selected-card">
      <h2>{block.name}</h2>
      <span className={`chip ${chipTone}`}>{chipLabel}</span>
    </header>
    <div className="facts">
      <Fact label="Voltages" value={voltages || "None"} />
      <Fact label="Busbars" value={busCountText} />
      <Fact label="Status" value={status.text} />
    </div>
    {status.problems.length > 0 && (
      <>
        <div className="panel-head">Problems<span>{status.problems.length}</span></div>
        {status.problems.map((problem) => (
          <button
            key={`${problem.kind}:${problem.quantity}:${problem.elementId}`}
            type="button"
            className="tree-row"
            onClick={() => showInWholeNetwork(problem.elementId)}
          >
            <span className={`dot ${problem.kind === "critical" ? "red" : "amber"}`} aria-hidden="true" />
            <span className="n">{problem.text}</span>
          </button>
        ))}
      </>
    )}
    <div className="property-actions">
      <button type="button" className="primary-button" onClick={() => showInWholeNetwork(targetBus)}>Show in whole network</button>
      <button type="button" className="toolbar-btn" onClick={() => setMakingSub(true)}>Make a substation</button>
    </div>
    {makingSub && <AddSubstationsDialog initialMode="choose" initialBuses={block.buses ?? []} onClose={() => setMakingSub(false)} />}
  </>;
}

function NoteSettings() {
  const { removeSelected, selectedAnnotation: note, updateNoteText } = useApp();
  if (!note) return null;
  return <>
    <header className="selected-card"><h2>Note</h2><p>{note.id}</p></header>
    <label className="property-block">Text<textarea defaultValue={note.text ?? ""} aria-label="Note text" onBlur={(event) => { const text = event.target.value; if (text !== (note.text ?? "")) updateNoteText(note.id, text); }} /></label>
    <div className="property-actions"><button type="button" className="danger-button" onClick={removeSelected}>Delete</button></div>
  </>;
}

function RelaySettings() {
  const { coordinationPairs, grid, relays, removeRelay, selectedId, tccCurrents, updateRelay } = useApp();
  const relay = relays.find((item) => item.id === selectedId);
  if (!relay) return null;
  const circuits = circuitsAtBusGroup(grid, relay.bus);
  const circuitOptions: string[][] = [["", "Not stated"], ...circuits.map((c) => [c.id, c.label])];
  if (relay.element && !circuits.some((c) => c.id === relay.element)) {
    circuitOptions.push([relay.element, `${relay.element} (not at this busbar)`]);
  }
  const handleBusChange = (bus: string) => {
    const nextCircuits = circuitsAtBusGroup(grid, bus);
    const keepElement = relay.element && nextCircuits.some((c) => c.id === relay.element);
    updateRelay(relay.id, keepElement ? { bus } : { bus, element: null });
  };
  const allChecks = coordinationPairs.filter((pair) => pair.upstream_relay === relay.id || pair.downstream_relay === relay.id).map((pair) => checkPair(grid, pair, tccCurrents.pairs)).filter((check) => check !== null);
  const rank = (c: NonNullable<(typeof allChecks)[number]>) => (c.margin ?? -9) - c.required;
  const worst = [...allChecks.filter((check) => check.known)].sort((a, b) => rank(a) - rank(b))[0];
  const worstAny = worst ?? [...allChecks].sort((a, b) => rank(a) - rank(b))[0];
  return <>
    <header className="selected-card"><h2>{relay.name || relay.id}</h2><p>Protection device, {relay.id}</p></header>
    {worst && <div className="big-reading">
      <div className={`num ${worst.ok ? "" : "critical"}`}>{worst.margin == null ? "None" : fixed(worst.margin, 2)}<small>s margin</small></div>
      <p>{worst.ok
        ? `Meets the ${fixed(worst.required, 2)} s requirement`
        : worst.upstreamCurrent === 0
          ? "The upstream relay sees no current for this fault."
          : worst.margin == null
            ? "One relay does not trip at its current. Check the pickups."
            : `Needs ${fixed(worst.required, 2)} s. Raise the time dial of ${worst.upstream.name || worst.upstream.id} or lower ${worst.downstream.name || worst.downstream.id}.`}</p>
    </div>}
    {worstAny?.messages.map((msg) => <p key={msg} className="empty">{msg}</p>)}
    <div className="panel-head">Settings</div>
    <Field label="Name" value={relay.name ?? ""} onSave={(name) => updateRelay(relay.id, { name })} />
    <Field label="Pickup" unit="A" numeric value={String(relayPickup(relay))} onSave={(value) => { if (Number(value) > 0) updateRelay(relay.id, { pickup_a: Number(value) }); }} />
    <Field label="CT primary" unit="A" numeric value={String(relay.ct_primary_a ?? "")} onSave={(value) => { if (Number(value) > 0) updateRelay(relay.id, { ct_primary_a: Number(value) }); }} />
    <Field label="Time dial" numeric value={String(relayTms(relay))} onSave={(value) => { if (Number(value) > 0) updateRelay(relay.id, { tms: Number(value) }); }} />
    <Choice label="Curve" value={relay.curve ?? "iec_standard_inverse"} options={RELAY_CURVES.map((curve) => [curve.id, curve.label])} onSave={(curve) => updateRelay(relay.id, { curve })} />
    <Choice label="Busbar" value={relay.bus} options={(grid.buses ?? []).map((bus) => [bus.id, bus.name || bus.id])} onSave={handleBusChange} />
    <Choice label="Circuit" value={relay.element ?? ""} options={circuitOptions} onSave={(element) => updateRelay(relay.id, { element: element || null })} />
    {!relay.element && <p className="empty">Arc-flash times stay "assumed" until the circuit is set.</p>}
    <div className="property-actions"><button type="button" className="danger-button" onClick={() => removeRelay(relay.id)}>Delete</button></div>
  </>;
}

function ElementSettings() {
  const { busChoices, deleteSelectedFromNetwork, diagramOnScreen, grid, mode, openEditor, overviewOnScreen, properties, removeFromActiveDiagram, removeSelected, rotateSelected, selected, selectedOnDiagram, updateGrid } = useApp();
  if (!selected) return null;
  const { kind, element } = selected;
  const canRotate = !overviewOnScreen && selectedOnDiagram && kind !== "line" && kind !== "switch";
  const save = (key: string) => (value: string) => updateGrid((model) => updateProperty(model, kind, element.id, key, value));
  const field = (spec: PropertySpec) => {
    const options = CHOICES[kind]?.[spec.key] ?? (BUS_KEYS.has(spec.key) ? busChoices.map((id) => [id, grid.buses?.find((bus) => bus.id === id)?.name || id]) : null);
    const value = spec.key === "closed" ? String(spec.value !== false) : String(spec.value ?? "");
    return options
      ? <Choice key={spec.key} label={spec.label} value={value || options[0]?.[0] || ""} options={options} onSave={save(spec.key)} />
      : <Field key={spec.key} label={spec.label} unit={spec.unit} numeric={!TEXT_KEYS.has(spec.key)} value={value} onSave={save(spec.key)} />;
  };
  const isNode = kind === "bus" && isConnectionPoint(element as Bus);
  const reliability = properties.filter((spec) => spec.key.startsWith("reliability_") || spec.key === "customers");
  const phases = properties.filter((spec) => PHASE_KEYS.test(spec.key));
  const main = properties.filter((spec) => !reliability.includes(spec) && !phases.includes(spec));
  return <>
    <header className="selected-card">
      <h2>{isNode ? "Connection point" : elementName(element)}</h2>
      {isNode && <p>{elementName(element)}</p>}
      <StatusChip id={element.id} kind={kind} />
    </header>
    <Reading id={element.id} kind={kind} />
    <Summary id={element.id} kind={kind} />
    {hasEditor(kind) && <div className="property-actions"><button type="button" className="toolbar-btn" onClick={() => openEditor(kind, element.id)}>Open editor</button></div>}
    <div className="panel-head">{isNode ? "Connection point" : KIND[kind]} Configuration</div>
    {main.map(field)}
    {kind === "generator" && <GeneratorNote generator={element as Generator} />}
    {phases.length > 0 && <details className="property-group"><summary>Per phase</summary>{phases.map(field)}</details>}
    {reliability.length > 0 && <details className="property-group"><summary>Reliability</summary>{reliability.map(field)}</details>}
    {kind === "bus" && <Connected bus={element.id} />}
    {mode === "build" && (diagramOnScreen ? (
      <div className="property-actions">
        <button type="button" className="toolbar-btn" disabled={!canRotate} onClick={rotateSelected}>Rotate</button>
        <button type="button" className="toolbar-btn" disabled={kind === "line" || kind === "switch" || !selectedOnDiagram} onClick={removeFromActiveDiagram}>Remove from diagram</button>
        <button type="button" className="danger-button" onClick={deleteSelectedFromNetwork}>Delete from network</button>
      </div>
    ) : (
      <div className="property-actions">
        <button type="button" className="toolbar-btn" disabled={!canRotate} onClick={rotateSelected}>Rotate</button>
        <button type="button" className="danger-button" onClick={removeSelected}>Delete</button>
      </div>
    ))}
  </>;
}

/** Says where the short-circuit data stands, so typical values never pass for nameplate data. */
function GeneratorNote({ generator }: { generator: Generator }) {
  if (generator.xdss_pu == null || generator.cos_phi == null) return <p className="empty">A short circuit needs the subtransient reactance and the rated power factor.</p>;
  if (generator.xdss_pu === TYPICAL_GENERATOR.xdss_pu && generator.cos_phi === TYPICAL_GENERATOR.cos_phi) return <p className="empty">X″d and power factor are typical starting values. Check them against the nameplate.</p>;
  return null;
}

const TONES = { normal: ["", "Normal"], warning: ["amber", "Warning"], critical: ["red", "Critical"] } as const;

/** Results that still belong to the model on screen. */
export function useFresh() {
  const { grid, overlays } = useApp();
  const key = modelKey(grid);
  return {
    lf: overlays.load_flow?.key === key ? overlays.load_flow.data : undefined,
    faults: overlays.short_circuit?.key === key ? overlays.short_circuit.data.short_circuit : undefined,
  };
}

/** Verdict from the last run. Without a run there is none. */
function StatusChip({ id, kind }: { id: string; kind: ElementKind }) {
  const { grid } = useApp();
  const { faults, lf } = useFresh();
  const vm = kind === "bus" ? lf?.buses?.[id]?.vm_pu : undefined;
  const loading = kind === "line" ? lf?.lines?.[id]?.loading_percent : lf?.transformers?.[id]?.loading_percent;
  const sw = kind === "switch" ? grid.switches?.find((item) => item.id === id) : undefined;
  const swFault = sw ? switchFault(sw, faults) : undefined;
  const tone = vm != null ? voltageTone(vm) : loading != null ? loadingTone(loading) : sw ? breakerDuty(sw, swFault)?.tone : undefined;
  if (tone === "normal" && sw && breakerDuty(sw, swFault)?.makingUnchecked) return <span className="chip amber">Making not checked</span>;
  return tone ? <span className={`chip ${TONES[tone][0]}`}>{TONES[tone][1]}</span> : null;
}

function Summary({ id, kind }: { id: string; kind: ElementKind }) {
  const { activePack, grid } = useApp();
  const { faults, lf } = useFresh();
  const bus = kind === "bus" ? grid.buses?.find((item) => item.id === id) : undefined;
  const isNode = bus ? isConnectionPoint(bus) : false;
  const vm = lf?.buses?.[id]?.vm_pu;
  const loads = bus ? [...(grid.loads ?? []), ...(grid.motors ?? [])].filter((item) => item.bus === id) : [];
  return <div className="facts">
    <Fact label="Type" value={isNode ? "Connection point" : KIND[kind]} />
    <Fact label="Tag / ID" value={id} />
    {bus && <>
      <Fact label="Voltage" value={volts(bus.vn_kv)} />
      <Fact label="Frequency" value={`${grid.frequency_hz ?? activePack?.frequency_hz ?? 50} Hz`} />
      <Fact label="Status" value={vm == null ? "Load flow not run" : `${TONES[voltageTone(vm)][1]} (${fixed(vm, 3)} pu)`} />
      <Fact label="Short circuit I″k" value={faults?.[id]?.ikss_ka == null ? "Not run" : `${fixed(faults[id].ikss_ka, 1)} kA`} />
      <Fact label="Connected loads" value={loads.length ? `${loads.length} (${loads.map((item) => item.name || item.id).join(", ")})` : "None"} />
    </>}
  </div>;
}

/** The one number this study is about for this element, then the rest. */
function Reading({ id, kind }: { id: string; kind: ElementKind }) {
  const { grid, mode, overlays } = useApp();
  const { stale } = useNotes();
  const wrap = (body: ReactNode, facts?: ReactNode) => <div className={stale ? "stale" : ""}><div className="big-reading">{body}</div>{facts && <div className="facts">{facts}</div>}</div>;
  if (mode === "lf") {
    const data = overlays.load_flow?.data;
    const bus = kind === "bus" ? data?.buses?.[id] : undefined;
    if (bus) {
      const kv = bus.vm_pu * (grid.buses?.find((item) => item.id === id)?.vn_kv ?? 0);
      return wrap(<><div className={`num ${voltageTone(bus.vm_pu)}`}>{fixed(bus.vm_pu, 3)}<small>pu</small></div><VoltageBand value={bus.vm_pu} width={250} scale /><p>{volts(kv)} line to line, angle {fixed(bus.va_degree, 1)}°</p></>);
    }
    const branch = kind === "line" ? data?.lines?.[id] : kind === "transformer" || kind === "transformer3w" ? data?.transformers?.[id] : undefined;
    if (branch) return wrap(<><div className={`num ${loadingTone(branch.loading_percent)}`}>{fixed(branch.loading_percent, 1)}<small>% loaded</small></div><Meter percent={branch.loading_percent} width={250} /></>,
      <><Megafact label="Active power" mega={branch.p_from_mw} base="W" /><Megafact label="Reactive power" mega={branch.q_from_mvar} base="var" /><Fact label="Current" value={fixed(branch.i_ka * 1000, branch.i_ka < 0.01 ? 1 : 0)} unit="A" /><Megafact label="Losses" mega={branch.pl_mw} base="W" /></>);
  }
  if (mode === "sc") {
    const faults = overlays.short_circuit?.data.short_circuit;
    const row = kind === "bus" ? faults?.[id] : undefined;
    if (row) return wrap(<><div className="num">{fixed(row.ikss_ka, 2)}<small>kA</small></div><p>Initial symmetrical current I″k</p></>,
      <>{row.ip_ka != null && <Fact label="Peak current ip" value={fixed(row.ip_ka, 1)} unit="kA" />}{row.ith_ka != null && <Fact label="Thermal current Ith" value={fixed(row.ith_ka, 1)} unit="kA" />}{row.skss_mw != null && <Fact label="Fault power S″k" value={fixed(row.skss_mw, 1)} unit="MVA" />}</>);
    const sw = kind === "switch" ? grid.switches?.find((item) => item.id === id) : undefined;
    const at = sw && switchFault(sw, faults);
    const duty = sw && breakerDuty(sw, at);
    if (duty && at) {
      const making = duty.making != null && duty.making > 100;
      return wrap(<><div className={`num ${duty.tone}`}>{fixed(duty.used, 0)}<small>% of {duty.limitedByMaking ? "making" : "breaking"} capacity</small></div><Meter percent={duty.used} width={250} /></>,
        <><Fact label="Fault current" value={fixed(at.ikss_ka, 1)} unit="kA" />{at.ip_ka != null && <Fact label="Peak current" value={<span className={making ? "critical" : ""}>{fixed(at.ip_ka, 1)}</span>} unit="kA" />}{duty.makingUnchecked && <Fact label="Peak current" value="Not calculated for this fault type" />}{sw.rated_making_ka != null && <Fact label="Making capacity" value={fixed(sw.rated_making_ka, 1)} unit="kA" />}</>);
    }
  }
  if (mode === "arc" && kind === "bus") {
    const row = overlays.arc_flash?.data.find((item) => item.bus_id === id);
    const clearing = row ? arcClearingInfo(row) : null;
    if (row?.error) return wrap(<p className="warning">{row.error}</p>, null);
    if (row?.incident_energy_cal_cm2 != null) return wrap(<><div className={`num ${arcTone(row.incident_energy_cal_cm2)}`}>{fixed(row.incident_energy_cal_cm2, 1)}<small>cal/cm²</small></div><p>PPE category {row.ppe_category ?? "not given"}</p></>,
      <>{row.arc_flash_boundary_mm != null && <Fact label="Arc flash boundary" value={fixed(row.arc_flash_boundary_mm / 1000, 2)} unit="m" />}{row.arcing_current_ka != null && <Fact label="Arcing current" value={fixed(row.arcing_current_ka, 1)} unit="kA" />}{row.working_distance_mm != null && <Fact label="Working distance" value={fixed(row.working_distance_mm, 0)} unit="mm" />}{clearing?.timeS != null && <Fact label="Clearing time" value={clearing.text} />}</>);
  }
  return null;
}

const touches = (grid: Grid, bus: string) =>
  palette.flatMap(({ kind }) =>
    kind === "bus"
      ? []
      : records(grid, kind)
          .filter(
            (element) =>
              [...BUS_KEYS].some((key) => (element as unknown as Record<string, unknown>)[key] === bus) ||
              (kind === "switch" && (element as Switch).element_type === "bus" && (element as Switch).element === bus),
          )
          .map((element) => ({ kind, element })),
  );

function Connected({ bus }: { bus: string }) {
  const { grid, select } = useApp();
  const { notes } = useNotes();
  const list = touches(grid, bus);
  return <><div className="panel-head">Connected here<span>{list.length}</span></div>
    {list.map(({ kind, element }) => <button key={element.id} type="button" className="tree-row" onClick={() => select(element.id)}><SymbolIcon kind={kind} /><span className="n">{elementName(element)}</span><span className="v">{notes.get(element.id)?.short}</span></button>)}
    {!list.length && <p className="empty">Nothing yet.</p>}</>;
  }

  const USES_BUS: StudyActionId[] = ["qv_curve", "harmonic_scan", "motor_starting", "ieee519", "hosting_capacity", "run_dynamics", "dynamics_andes"];

function StudySettings() {
  const { busChoices, grid, lang, motorKva, resolvedTargetBusId, setMotorKva, setTargetBusId, studyId } = useApp();
  const study = STUDY_ACTIONS.find((item) => item.id === studyId);
  if (!study) return null;
  return <>
    <header className="selected-card"><h2>{studyLabel(study.id, study.label, lang)}</h2><p>{study.description}</p></header>
    {USES_BUS.includes(study.id) && <Choice label="Busbar" value={resolvedTargetBusId()} options={busChoices.map((id) => [id, grid.buses?.find((bus) => bus.id === id)?.name || id])} onSave={setTargetBusId} />}
    {study.id === "motor_starting" && <Field label="Motor size" unit="kVA" numeric value={String(motorKva)} onSave={setMotorKva} />}
    {study.id === "line_constants" && <LineConstantsPanel />}
    {(study.id === "dynamics_andes" || study.id === "run_dynamics") && <DynScenariosPanel />}
    {study.id === "dynamics_andes" && <AndesPanel />}
    {!USES_BUS.includes(study.id) && study.id !== "line_constants" && <p className="empty">Uses the model as drawn. No settings needed.</p>}
  </>;
}
