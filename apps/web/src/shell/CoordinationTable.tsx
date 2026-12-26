import { useState } from "react";
import { useApp } from "../app/controller";
import { checkPair, circuitsAtBusGroup, relayPickup, relayTime, relayTms } from "../model/coordination";
import { fixed } from "../model/annotate";
import { curveColour } from "./CoordinationPlot";
import { RELAY_CURVES } from "../model/tcc";

/** Devices and the pairs that must be selective with each other. */
export function CoordinationTable() {
  const app = useApp();
  const { addCoordinationPair, addRelay, busChoices, coordinationPairs, grid, relays, removeCoordinationPair, removeRelay, select, selectedId, tccCurrents } = app;
  const [adding, setAdding] = useState<"device" | "pair" | null>(null);
  const busName = (id: string) => grid.buses?.find((bus) => bus.id === id)?.name || id;
  const relayName = (id: string) => relays.find((relay) => relay.id === id)?.name || id;
  const seconds = (value: number | null) => (value == null ? "No trip" : fixed(value, 3));
  const selectedBus = app.relayBus || busChoices[0] || "";
  const formCircuits = selectedBus ? circuitsAtBusGroup(grid, selectedBus) : [];
  const formElement = app.relayElement === undefined
    ? (formCircuits.length === 1 ? formCircuits[0].id : "")
    : app.relayElement;
  const circuitLabel = (busId: string, elementId: string | null | undefined) => {
    if (!elementId) return "Not stated";
    return circuitsAtBusGroup(grid, busId).find((c) => c.id === elementId)?.label ?? elementId;
  };
  const onBusSelect = (bus: string) => {
    app.setRelayBus(bus);
    const nextCircuits = circuitsAtBusGroup(grid, bus);
    if (app.relayElement && nextCircuits.some((c) => c.id === app.relayElement)) return;
    app.setRelayElement(nextCircuits.length === 1 ? nextCircuits[0].id : "");
  };
  const notes: string[] = [];
  const seenNotes = new Set<string>();
  const pushNote = (text: string) => {
    if (text && !seenNotes.has(text)) {
      seenNotes.add(text);
      notes.push(text);
    }
  };
  for (const pair of coordinationPairs) {
    const entry = tccCurrents.pairs[pair.id];
    if (!entry?.messages?.length) continue;
    const prefix = `${relayName(pair.upstream_relay)} / ${relayName(pair.downstream_relay)}: `;
    for (const msg of entry.messages) pushNote(`${prefix}${msg}`);
  }
  for (const msg of tccCurrents.messages) pushNote(msg);

  return (
    <div className="coordination-table">
      {relays.length > 0 && <table>
        <thead><tr><th>Device</th><th>Busbar</th><th>Circuit</th><th>Curve</th><th className="r">Pickup, A</th><th className="r">Time dial</th><th className="r">Trips at its own fault, s</th><th /></tr></thead>
        <tbody>{relays.map((relay, index) => {
          const amps = tccCurrents.relays[relay.id];
          return (
            <tr key={relay.id} className={`relay-row${selectedId === relay.id ? " on" : ""}`} onClick={() => select(relay.id)}>
              <td><i className="swatch" style={{ background: curveColour(index) }} />{relay.name || relay.id}</td>
              <td>{busName(relay.bus)}</td>
              <td>{circuitLabel(relay.bus, relay.element)}</td>
              <td>{RELAY_CURVES.find((curve) => curve.id === (relay.curve ?? "iec_standard_inverse"))?.label}</td>
              <td className="r">{relayPickup(relay)}</td><td className="r">{fixed(relayTms(relay), 2)}</td>
              <td className="r">{amps != null ? seconds(relayTime(relay, amps)) : ""}</td>
              <td className="r"><button type="button" className="mini-button" aria-label={`Remove ${relay.name || relay.id}`} onClick={(event) => { event.stopPropagation(); removeRelay(relay.id); }}>Remove</button></td>
            </tr>
          );
        })}</tbody>
      </table>}
      {coordinationPairs.length > 0 && <table className="pair-table">
        <thead><tr><th>Must wait</th><th>For</th><th className="r">Upstream, A</th><th className="r">Downstream, A</th><th className="r">Upstream, s</th><th className="r">Downstream, s</th><th className="r">Margin, s</th><th className="r">Needed, s</th><th>Result</th><th /></tr></thead>
        <tbody>{coordinationPairs.map((pair) => {
          const check = checkPair(grid, pair, tccCurrents.pairs);
          return (
            <tr key={pair.id} className="pair-row" onClick={() => select(pair.upstream_relay)}>
              <td>{relayName(pair.upstream_relay)}</td><td>{relayName(pair.downstream_relay)}</td>
              <td className="r">{check?.upstreamCurrent != null ? Math.round(check.upstreamCurrent) : ""}</td>
              <td className="r">{check?.downstreamCurrent != null ? Math.round(check.downstreamCurrent) : ""}</td>
              <td className="r">{check?.known ? seconds(check.upstreamTime) : ""}</td><td className="r">{check?.known ? seconds(check.downstreamTime) : ""}</td>
              <td className="r">{check?.margin != null ? fixed(check.margin, 3) : ""}</td><td className="r">{fixed(pair.required_cti_s ?? 0.3, 2)}</td>
              <td>{!check?.known ? "Not checked" : check.ok ? "Selective" : <span className="critical">{check.upstreamCurrent === 0 ? "Upstream sees no current" : check.margin == null ? "One device does not trip" : "Too close"}</span>}</td>
              <td className="r"><button type="button" className="mini-button" aria-label={`Remove pair ${pair.id}`} onClick={(event) => { event.stopPropagation(); removeCoordinationPair(pair.id); }}>Remove</button></td>
            </tr>
          );
        })}</tbody>
      </table>}
      {notes.map((msg) => <p key={msg} className="empty">{msg}</p>)}
      <div className="table-actions">
        <button type="button" className="toolbar-btn" aria-expanded={adding === "device"} onClick={() => setAdding(adding === "device" ? null : "device")}>Add device</button>
        {relays.length >= 2 && <button type="button" className="toolbar-btn" aria-expanded={adding === "pair"} onClick={() => setAdding(adding === "pair" ? null : "pair")}>Add pair</button>}
      </div>
      {adding === "device" && <form className="inline-form device-form" onSubmit={(event) => { event.preventDefault(); addRelay(); }}>
        <label>Busbar<select value={selectedBus} onChange={(event) => onBusSelect(event.target.value)}>{busChoices.map((id) => <option key={id} value={id}>{busName(id)}</option>)}</select></label>
        <label>Circuit<select value={formElement} onChange={(event) => app.setRelayElement(event.target.value)}><option value="">Not stated</option>{formCircuits.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}</select></label>
        <label>CT primary (A)<input type="number" step="any" min="1" value={app.relayCt} onChange={(event) => app.setRelayCt(event.target.value)} /></label>
        <label>Pickup (A)<input type="number" step="any" min="1" value={app.relayPickup} onChange={(event) => app.setRelayPickup(event.target.value)} /></label>
        <label>Curve<select value={app.relayCurve} onChange={(event) => app.setRelayCurve(event.target.value)}>{RELAY_CURVES.map((curve) => <option key={curve.id} value={curve.id}>{curve.label}</option>)}</select></label>
        <label>Time dial<input type="number" step="any" min="0.01" value={app.relayTms} onChange={(event) => app.setRelayTms(event.target.value)} /></label>
        <button className="toolbar-btn">Add this device</button>
        {!formElement && <span className="empty">Arc-flash times stay "assumed" until the circuit is set.</span>}
      </form>}
      {adding === "pair" && relays.length >= 2 && <form className="inline-form pair-form" onSubmit={(event) => { event.preventDefault(); addCoordinationPair(); }}>
        <label>Downstream<select value={app.pairDownstream || relays[0].id} onChange={(event) => app.setPairDownstream(event.target.value)}>{relays.map((relay) => <option key={relay.id} value={relay.id}>{relay.name || relay.id}</option>)}</select></label>
        <label>Upstream<select value={app.pairUpstream || relays[relays.length - 1].id} onChange={(event) => app.setPairUpstream(event.target.value)}>{relays.map((relay) => <option key={relay.id} value={relay.id}>{relay.name || relay.id}</option>)}</select></label>
        <label>Margin needed (s)<input type="number" step="any" min="0.05" value={app.pairCti} onChange={(event) => app.setPairCti(event.target.value)} /></label>
        <button className="toolbar-btn">Add this pair</button>
      </form>}
    </div>
  );
}
