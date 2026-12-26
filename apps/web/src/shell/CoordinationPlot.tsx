import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { useApp } from "../app/controller";
import { checkPair, relayPickup, relayTime, relayTms, relayVoltageScale } from "../model/coordination";
import type { Relay } from "../model/voltgrid";
import { fixed } from "../model/annotate";

/** Curve colours. Red and amber are left out: they only ever mean a limit. */
export const CURVE_COLOURS = ["var(--act)", "var(--hv)", "var(--curve-3)", "var(--curve-4)", "var(--curve-5)", "var(--ink2)"];
export const curveColour = (index: number) => CURVE_COLOURS[index % CURVE_COLOURS.length];

const T0 = -2;
const T1 = 2.5;
const PAD = { left: 62, top: 22, right: 24, bottom: 46 };
const roundPickup = (amps: number) => { const step = amps >= 1000 ? 10 : amps >= 100 ? 5 : 1; return Math.max(1, Math.round(amps / step) * step); };
const roundTms = (tms: number) => Math.max(0.01, Math.min(3, Math.round(tms * 100) / 100));

export function CoordinationPlot() {
  const { relays, relaysFromDrawing } = useApp();
  if (relays.length) return <Plot />;
  return (
    <div className="stage-empty">
      <h1>No protection devices yet</h1>
      <p>Coordination compares when each breaker trips. Start from the breakers on the drawing, then drag the curves to set them.</p>
      <button type="button" className="primary-button" onClick={relaysFromDrawing}>Create from breakers</button>
    </div>
  );
}

function Plot() {
  const { coordinationPairs, grid, relays, select, selectedId, tccBusy, tccCurrents, updateRelay } = useApp();
  const holder = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 900, h: 520 });
  const [draft, setDraft] = useState<Relay | null>(null);
  const drag = useRef<{ relay: Relay; current: number; time: number; x: number; y: number } | null>(null);
  useEffect(() => {
    if (!holder.current) return;
    const watch = new ResizeObserver(([entry]) => setSize({ w: Math.max(420, entry.contentRect.width), h: Math.max(240, entry.contentRect.height) }));
    watch.observe(holder.current);
    return () => watch.disconnect();
  }, []);

  const shown = useMemo(() => (draft ? relays.map((relay) => (relay.id === draft.id ? draft : relay)) : relays), [draft, relays]);
  const live = useMemo(() => ({ ...grid, relays: shown }), [grid, shown]);
  const scale = useMemo(() => relayVoltageScale(grid, relays), [grid, relays]);
  const checks = coordinationPairs.map((pair) => checkPair(live, pair, tccCurrents.pairs)).filter((check) => check !== null);
  const check = checks.find((item) => item.upstream.id === selectedId || item.downstream.id === selectedId) ?? checks.find((item) => !item.ok) ?? checks[0];

  // Axes come from the saved settings, so they hold still during a drag.
  const [i0, i1] = useMemo(() => {
    const amps: number[] = [];
    for (const relay of relays) {
      const f = scale.factor(relay);
      amps.push(relayPickup(relay) * f);
      const own = tccCurrents.relays[relay.id];
      if (own != null && own > 0) amps.push(own * f);
    }
    for (const pair of coordinationPairs) {
      const entry = tccCurrents.pairs[pair.id];
      if (!entry) continue;
      const up = relays.find((relay) => relay.id === pair.upstream_relay);
      const down = relays.find((relay) => relay.id === pair.downstream_relay);
      if (up && entry.upstream != null && entry.upstream > 0) amps.push(entry.upstream * scale.factor(up));
      if (down && entry.downstream != null && entry.downstream > 0) amps.push(entry.downstream * scale.factor(down));
    }
    const positive = amps.filter((value) => value > 0);
    if (!positive.length) return [1, 5];
    const low = Math.log10(Math.min(...positive)) - 0.35;
    return [Math.floor(low * 2) / 2, Math.max(Math.ceil((Math.log10(Math.max(...positive)) + 0.25) * 2) / 2, low + 2)];
  }, [coordinationPairs, relays, scale, tccCurrents]);
  const w = size.w - PAD.left - PAD.right;
  const h = size.h - PAD.top - PAD.bottom;
  const px = (amps: number) => PAD.left + ((Math.log10(amps) - i0) / (i1 - i0)) * w;
  const py = (seconds: number) => PAD.top + ((T1 - Math.log10(Math.max(seconds, 1e-6))) / (T1 - T0)) * h;
  const ampsAt = (x: number) => 10 ** (i0 + ((x - PAD.left) / w) * (i1 - i0));
  const secondsAt = (y: number) => 10 ** (T1 - ((y - PAD.top) / h) * (T1 - T0));

  const ticks = (from: number, to: number) => {
    const out: Array<{ value: number; major: boolean }> = [];
    for (let decade = Math.floor(from); decade <= to; decade += 1) for (let k = 1; k < 10; k += 1) {
      const value = k * 10 ** decade;
      if (Math.log10(value) >= from - 1e-9 && Math.log10(value) <= to + 1e-9) out.push({ value: Number(value.toPrecision(1)), major: k === 1 });
    }
    return out;
  };
  const ampText = (value: number) => (value >= 1000 ? `${value / 1000} kA` : `${value} A`);

  const start = (relay: Relay) => (event: ReactPointerEvent<SVGPathElement>) => {
    if (event.button !== 0) return;
    const box = event.currentTarget.ownerSVGElement!.getBoundingClientRect();
    event.currentTarget.setPointerCapture(event.pointerId);
    select(relay.id);
    drag.current = { relay, x: event.clientX, y: event.clientY, current: ampsAt(event.clientX - box.left), time: secondsAt(event.clientY - box.top) };
  };
  const move = (event: ReactPointerEvent<SVGPathElement>) => {
    const from = drag.current;
    if (!from || Math.hypot(event.clientX - from.x, event.clientY - from.y) < 3 && !draft) return;
    const box = event.currentTarget.ownerSVGElement!.getBoundingClientRect();
    // On log axes, sliding a curve scales its pickup and its time dial.
    setDraft({
      ...from.relay,
      pickup_a: roundPickup((relayPickup(from.relay) * ampsAt(event.clientX - box.left)) / from.current),
      tms: roundTms((relayTms(from.relay) * secondsAt(event.clientY - box.top)) / from.time),
    });
  };
  const stop = (save: boolean) => () => {
    drag.current = null;
    if (draft && save) updateRelay(draft.id, { pickup_a: draft.pickup_a, tms: draft.tms });
    setDraft(null);
  };

  const kvText = (kv: number) => `${+kv.toFixed(4)} kV`;
  const both = check?.upstreamTime != null && check.downstreamTime != null ? { up: py(check.upstreamTime), down: py(check.downstreamTime) } : null;
  const downBaseAmps = check?.downstreamCurrent != null && check.downstreamCurrent > 0 ? check.downstreamCurrent * scale.factor(check.downstream) : null;
  const upBaseAmps = check?.upstreamCurrent != null && check.upstreamCurrent > 0 ? check.upstreamCurrent * scale.factor(check.upstream) : null;
  const faultX = downBaseAmps != null ? px(downBaseAmps) : null;
  const upFaultX = upBaseAmps != null && downBaseAmps != null && Math.abs(upBaseAmps - downBaseAmps) / downBaseAmps > 0.01 ? px(upBaseAmps) : null;
  const faultBus = check && (grid.buses?.find((bus) => bus.id === check.downstream.bus)?.name || check.downstream.bus);
  const downKv = check ? scale.busKv(check.downstream.bus) : null;
  const upKv = check ? scale.busKv(check.upstream.bus) : null;
  const flip = faultX != null && faultX > size.w - 170;
  const upFlip = upFaultX != null && upFaultX > size.w - 170;
  const marginUpX = upFaultX ?? faultX;
  return (
    <div className="coordination" ref={holder}>
      <svg className="tcc-plot" width={size.w} height={size.h} role="group" aria-label="Time-current curves">
        <defs><clipPath id="tcc-area"><rect x={PAD.left} y={PAD.top} width={w} height={h} /></clipPath></defs>
        {ticks(i0, i1).map(({ value, major }) => <g key={`i${value}`}><path className={`tcc-gridline${major ? " major" : ""}`} d={`M${px(value)} ${PAD.top}v${h}`} />{(major || String(value)[0] === "3") && <text className="tcc-axis-label" x={px(value)} y={PAD.top + h + 18} textAnchor="middle">{ampText(value)}</text>}</g>)}
        {ticks(T0, T1).map(({ value, major }) => <g key={`t${value}`}><path className={`tcc-gridline${major ? " major" : ""}`} d={`M${PAD.left} ${py(value)}h${w}`} />{major && <text className="tcc-axis-label" x={PAD.left - 8} y={py(value) + 4} textAnchor="end">{value} s</text>}</g>)}
        <text className="tcc-axis-label" x={PAD.left + w} y={size.h - 8} textAnchor="end">{scale.mixed && scale.baseKv != null ? `Current at ${kvText(scale.baseKv)}` : "Current"}</text>
        <g clipPath="url(#tcc-area)">
          {shown.map((relay, index) => {
            const f = scale.factor(relay);
            const from = Math.log10(relayPickup(relay) * f * 1.03);
            const top = 10 ** (T1 + 0.3);
            let d = "";
            let label: { x: number; y: number } | null = null;
            for (let k = 0; k <= 140; k += 1) {
              const baseAmps = 10 ** (from + (k / 140) * (i1 - from));
              const time = relayTime(relay, baseAmps / f);
              if (time == null || time > top) continue;
              d += `${d ? "L" : "M"}${px(baseAmps).toFixed(1)} ${py(time).toFixed(1)}`;
              if (!label && py(time) > PAD.top + 26 + index * 22) label = { x: px(baseAmps) + 12, y: py(time) };
            }
            const on = selectedId === relay.id;
            return (
              <g key={relay.id} data-relay={relay.id}>
                <path className="tcc-grab" d={d} tabIndex={0} role="button"
                  aria-label={`${relay.name || relay.id}: pickup ${relayPickup(relay)} A, time dial ${relayTms(relay)}. Arrow keys adjust.`}
                  onPointerDown={start(relay)} onPointerMove={move} onPointerUp={stop(true)} onPointerCancel={stop(false)}
                  onFocus={() => select(relay.id)}
                  onKeyDown={(event) => {
                    const step = ({ ArrowUp: { tms: roundTms(relayTms(relay) + 0.01) }, ArrowDown: { tms: roundTms(relayTms(relay) - 0.01) }, ArrowRight: { pickup_a: roundPickup(relayPickup(relay) * 1.02 + 1) }, ArrowLeft: { pickup_a: roundPickup(relayPickup(relay) / 1.02 - 1) } } as Record<string, Partial<Relay>>)[event.key];
                    if (step) { event.preventDefault(); updateRelay(relay.id, step); }
                  }} />
                <path className={`tcc-curve${on ? " on" : ""}`} d={d} style={{ stroke: curveColour(index) }} />
                {label && <text className="tcc-name" x={label.x} y={label.y} style={{ fill: curveColour(index) }}>{relay.name || relay.id}</text>}
              </g>
            );
          })}
        </g>
        {faultX != null && check && <>
          <path className="tcc-fault" d={`M${faultX} ${PAD.top}v${h}`} />
          <text className="tcc-axis-label" x={faultX + (flip ? -8 : 8)} y={PAD.top + 14} textAnchor={flip ? "end" : "start"}>Fault at {faultBus}, {fixed(check.downstreamCurrent! / 1000, 1)} kA{scale.mixed && downKv != null ? ` at ${kvText(downKv)}` : ""}</text>
          {upFaultX != null && <>
            <path className="tcc-fault" d={`M${upFaultX} ${PAD.top}v${h}`} />
            <text className="tcc-axis-label" x={upFaultX + (upFlip ? -8 : 8)} y={PAD.top + 28} textAnchor={upFlip ? "end" : "start"}>{check.upstream.name || check.upstream.id} sees {fixed(check.upstreamCurrent! / 1000, 1)} kA{scale.mixed && upKv != null ? ` at ${kvText(upKv)}` : ""}</text>
          </>}
          {both && marginUpX != null && <g className={check.ok ? "tcc-margin" : "tcc-margin critical"}>
            <path d={`M${marginUpX - 6} ${both.up}h12M${faultX - 6} ${both.down}h12M${marginUpX} ${both.up}H${faultX}V${both.down}`} />
            <text x={faultX + (flip ? -13 : 13)} textAnchor={flip ? "end" : "start"} y={Math.abs(both.up - both.down) < 40 ? Math.max(PAD.top + (upFaultX != null ? 46 : 34), Math.min(both.up, both.down) - 14) : (both.up + both.down) / 2 + 5}>{fixed(check.margin!, 2)}<tspan dx="3">s margin</tspan></text>
          </g>}
        </>}
      </svg>
      {tccBusy && <div className="canvas-tags"><span className="canvas-tag" role="status">Finding fault currents…</span></div>}
    </div>
  );
}
