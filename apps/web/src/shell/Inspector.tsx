import { useEffect, useRef, useState, type ReactNode } from "react";
import { useApp } from "../app/controller";
import { elementName, palette, records, updateProperty, type PropertySpec } from "../app/helpers";
import { SymbolIcon } from "../canvas/SymbolIcon";
import { arcTone, breakerDuty, fixed, power, volts } from "../model/annotate";
import { checkPair, relayPickup, relayTms } from "../model/coordination";
import { setAnnotationText, type ElementKind, type Grid } from "../model/flow";
import { studyLabel } from "../model/i18n";
import { loadingTone, voltageTone } from "../model/results";
import { STUDY_ACTIONS, type StudyActionId } from "../model/studies";
import { RELAY_CURVES } from "../model/tcc";
import { AndesPanel, DynScenariosPanel, LineConstantsPanel } from "../panels/StudiesPanel";
import { Meter, VoltageBand } from "./Gauges";
import { useNotes } from "./useNotes";

const KIND = Object.fromEntries(palette.map(({ kind, label }) => [kind, label])) as Record<ElementKind, string>;
const Fact = ({ label, value, unit }: { label: string; value: ReactNode; unit?: string }) => <div className="fact"><span>{label}</span><span>{value}{unit && <small>{unit}</small>}</span></div>;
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
  const { grid, mode, relays, selected, selectedAnnotation, selectedId } = useApp();
  const relay = mode === "tcc" ? relays.find((item) => item.id === selectedId) : undefined;
  return (
    <aside className="right-panel" aria-label="Properties">
      {mode === "all" ? <StudySettings />
        : relay ? <RelaySettings key={relay.id} />
        : selectedAnnotation ? <NoteSettings key={selectedAnnotation.id} />
        : selected ? <ElementSettings key={selected.element.id} />
        : <div className="empty">{mode === "tcc" ? "Select a curve or a device to change its settings." : (grid.buses?.length ? "Select equipment on the drawing, in the list or in the table." : "Place a busbar to start the drawing.")}</div>}
    </aside>
  );
}

function NoteSettings() {
  const { removeSelected, selectedAnnotation: note, updateGrid } = useApp();
  if (!note) return null;
  return <>
    <header className="selected-card"><h2>Note</h2><p>{note.id}</p></header>
    <label className="property-block">Text<textarea defaultValue={note.text ?? ""} aria-label="Note text" onBlur={(event) => { const text = event.target.value; if (text !== (note.text ?? "")) updateGrid((model) => setAnnotationText(model, note.id, text)); }} /></label>
    <div className="property-actions"><button type="button" className="danger-button" onClick={removeSelected}>Delete</button></div>
  </>;
}

function RelaySettings() {
  const { coordinationPairs, grid, relays, removeRelay, selectedId, tccCurrents, updateRelay } = useApp();
  const relay = relays.find((item) => item.id === selectedId);
  if (!relay) return null;
  const checks = coordinationPairs.filter((pair) => pair.upstream_relay === relay.id || pair.downstream_relay === relay.id).map((pair) => checkPair(grid, pair, tccCurrents.amps)).filter((check) => check !== null && check.current != null);
  const worst = checks.sort((a, b) => (a!.margin ?? -9) - a!.required - ((b!.margin ?? -9) - b!.required))[0];
  return <>
    <header className="selected-card"><h2>{relay.name || relay.id}</h2><p>Protection device, {relay.id}</p></header>
    {worst && <div className="big-reading">
      <div className={`num ${worst.ok ? "" : "critical"}`}>{worst.margin == null ? "None" : fixed(worst.margin, 2)}<small>s margin</small></div>
      <p>{worst.ok ? `Meets the ${fixed(worst.required, 2)} s requirement` : `Needs ${fixed(worst.required, 2)} s. Raise the time dial of ${worst.upstream.name || worst.upstream.id} or lower ${worst.downstream.name || worst.downstream.id}.`}</p>
    </div>}
    <div className="panel-head">Settings</div>
    <Field label="Name" value={relay.name ?? ""} onSave={(name) => updateRelay(relay.id, { name })} />
    <Field label="Pickup" unit="A" numeric value={String(relayPickup(relay))} onSave={(value) => { if (Number(value) > 0) updateRelay(relay.id, { pickup_a: Number(value) }); }} />
    <Field label="CT primary" unit="A" numeric value={String(relay.ct_primary_a ?? "")} onSave={(value) => { if (Number(value) > 0) updateRelay(relay.id, { ct_primary_a: Number(value) }); }} />
    <Field label="Time dial" numeric value={String(relayTms(relay))} onSave={(value) => { if (Number(value) > 0) updateRelay(relay.id, { tms: Number(value) }); }} />
    <Choice label="Curve" value={relay.curve ?? "iec_standard_inverse"} options={RELAY_CURVES.map((curve) => [curve.id, curve.label])} onSave={(curve) => updateRelay(relay.id, { curve })} />
    <Choice label="Protects" value={relay.bus} options={(grid.buses ?? []).map((bus) => [bus.id, bus.name || bus.id])} onSave={(bus) => updateRelay(relay.id, { bus })} />
    <div className="property-actions"><button type="button" className="danger-button" onClick={() => removeRelay(relay.id)}>Delete</button></div>
  </>;
}

function ElementSettings() {
  const { busChoices, grid, mode, properties, removeSelected, rotateSelected, selected, updateGrid } = useApp();
  if (!selected) return null;
  const { kind, element } = selected;
  const save = (key: string) => (value: string) => updateGrid((model) => updateProperty(model, kind, element.id, key, value));
  const field = (spec: PropertySpec) => {
    const options = CHOICES[kind]?.[spec.key] ?? (BUS_KEYS.has(spec.key) ? busChoices.map((id) => [id, grid.buses?.find((bus) => bus.id === id)?.name || id]) : null);
    const value = spec.key === "closed" ? String(spec.value !== false) : String(spec.value ?? "");
    return options
      ? <Choice key={spec.key} label={spec.label} value={value || options[0]?.[0] || ""} options={options} onSave={save(spec.key)} />
      : <Field key={spec.key} label={spec.label} unit={spec.unit} numeric={!TEXT_KEYS.has(spec.key)} value={value} onSave={save(spec.key)} />;
  };
  const reliability = properties.filter((spec) => spec.key.startsWith("reliability_") || spec.key === "customers");
  const phases = properties.filter((spec) => PHASE_KEYS.test(spec.key));
  const main = properties.filter((spec) => !reliability.includes(spec) && !phases.includes(spec));
  return <>
    <header className="selected-card"><h2>{elementName(element)}</h2><p>{KIND[kind]}, {element.id}</p></header>
    <Reading id={element.id} kind={kind} />
    <div className="panel-head">Data</div>
    {main.map(field)}
    {phases.length > 0 && <details className="property-group"><summary>Per phase</summary>{phases.map(field)}</details>}
    {reliability.length > 0 && <details className="property-group"><summary>Reliability</summary>{reliability.map(field)}</details>}
    {kind === "bus" && <Connected bus={element.id} />}
    {mode === "build" && <div className="property-actions">
      <button type="button" className="toolbar-btn" onClick={rotateSelected}>Rotate</button>
      <button type="button" className="danger-button" onClick={removeSelected}>Delete</button>
    </div>}
  </>;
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
    const at = sw && faults?.[sw.bus];
    const duty = sw && breakerDuty(sw, at);
    if (duty && at) {
      const making = duty.making != null && duty.making > 100;
      return wrap(<><div className={`num ${duty.tone}`}>{fixed(duty.used, 0)}<small>% of {duty.limitedByMaking ? "making" : "breaking"} capacity</small></div><Meter percent={duty.used} width={250} /></>,
        <><Fact label="Fault current" value={fixed(at.ikss_ka, 1)} unit="kA" />{at.ip_ka != null && <Fact label="Peak current" value={<span className={making ? "critical" : ""}>{fixed(at.ip_ka, 1)}</span>} unit="kA" />}{sw.rated_making_ka != null && <Fact label="Making capacity" value={fixed(sw.rated_making_ka, 1)} unit="kA" />}</>);
    }
  }
  if (mode === "arc" && kind === "bus") {
    const row = overlays.arc_flash?.data.find((item) => item.bus_id === id);
    if (row?.incident_energy_cal_cm2 != null) return wrap(<><div className={`num ${arcTone(row.incident_energy_cal_cm2)}`}>{fixed(row.incident_energy_cal_cm2, 1)}<small>cal/cm²</small></div><p>PPE category {row.ppe_category ?? "not given"}</p></>,
      <>{row.arc_flash_boundary_mm != null && <Fact label="Arc flash boundary" value={fixed(row.arc_flash_boundary_mm / 1000, 2)} unit="m" />}{row.arcing_current_ka != null && <Fact label="Arcing current" value={fixed(row.arcing_current_ka, 1)} unit="kA" />}{row.working_distance_mm != null && <Fact label="Working distance" value={fixed(row.working_distance_mm, 0)} unit="mm" />}{row.clearing_time_s != null && <Fact label="Clearing time" value={fixed(row.clearing_time_s, 2)} unit="s" />}</>);
  }
  return null;
}

const touches = (grid: Grid, bus: string) => palette.flatMap(({ kind }) => (kind === "bus" ? [] : records(grid, kind).filter((element) => [...BUS_KEYS].some((key) => (element as unknown as Record<string, unknown>)[key] === bus)).map((element) => ({ kind, element }))));

function Connected({ bus }: { bus: string }) {
  const { grid, select } = useApp();
  const { notes } = useNotes();
  const list = touches(grid, bus);
  return <><div className="panel-head">Connected here<span>{list.length}</span></div>
    {list.map(({ kind, element }) => <button key={element.id} type="button" className="tree-row" onClick={() => select(element.id)}><SymbolIcon kind={kind} /><span className="n">{elementName(element)}</span><span className="v">{notes.get(element.id)?.short}</span></button>)}
    {!list.length && <p className="empty">Nothing yet.</p>}</>;
}

const USES_BUS: StudyActionId[] = ["qv_curve", "harmonic_scan", "motor_starting", "ieee519", "hosting_capacity", "dynamics_andes"];

function StudySettings() {
  const { busChoices, grid, lang, motorKva, resolvedTargetBusId, setMotorKva, setTargetBusId, studyId } = useApp();
  const study = STUDY_ACTIONS.find((item) => item.id === studyId);
  if (!study) return null;
  return <>
    <header className="selected-card"><h2>{studyLabel(study.id, study.label, lang)}</h2><p>{study.description}</p></header>
    {USES_BUS.includes(study.id) && <Choice label="Busbar" value={resolvedTargetBusId()} options={busChoices.map((id) => [id, grid.buses?.find((bus) => bus.id === id)?.name || id])} onSave={setTargetBusId} />}
    {study.id === "motor_starting" && <Field label="Motor size" unit="kVA" numeric value={String(motorKva)} onSave={setMotorKva} />}
    {study.id === "line_constants" && <LineConstantsPanel />}
    {study.id === "dynamics_andes" && <><DynScenariosPanel /><AndesPanel /></>}
    {!USES_BUS.includes(study.id) && study.id !== "line_constants" && <p className="empty">Uses the model as drawn. No settings needed.</p>}
  </>;
}
