import { useEffect, useState } from "react";
import { useApp } from "../../app/controller";
import { errorDetail, objectRecord, palette, records } from "../../app/helpers";
import { volts } from "../../model/annotate";
import { bomSchedule, scheduleEquipment, type BomPayload } from "../../model/bomSchedule";
import { Card, PageFrame, voltageLevels } from "./Page";

/** Equipment on the drawing with the rates of the active pack. */
export function BomPage() {
  const { activePack, bomCurrency, busy, exportBomFile, grid, packCurrencies, packId, resolveApiBase, setBomCurrency, solverStatus } = useApp();
  const [bom, setBom] = useState<BomPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (solverStatus !== "ready") return;
    const cancel = new AbortController();
    setBom(null);
    setError(null);
    void (async () => {
      try {
        const response = await fetch(`${await resolveApiBase()}/bom`, {
          method: "POST", headers: { "Content-Type": "application/json" }, signal: cancel.signal,
          body: JSON.stringify({ grid, pack_id: packId, ...(bomCurrency ? { currency: bomCurrency } : {}) }),
        });
        const payload = await response.json().catch(() => null);
        if (!response.ok) throw new Error(errorDetail(payload, `HTTP ${response.status}`));
        if (!cancel.signal.aborted) setBom(payload as BomPayload);
      } catch (reason) {
        if (!cancel.signal.aborted) setError(reason instanceof Error ? reason.message : String(reason));
      }
    })();
    return () => cancel.abort();
  }, [bomCurrency, grid, packId, resolveApiBase, solverStatus]);

  const everything = scheduleEquipment(grid, palette.flatMap(({ kind, label }) =>
    records(grid, kind).map((element) => ({ id: element.id, kind, label, name: String(objectRecord(element).name || element.id) })),
  ));
  const rows = bomSchedule(everything, bom?.items ?? [], voltageLevels(grid).map(volts).join(", "));
  const money = (value: number) => value.toLocaleString("en-US", { maximumFractionDigits: 0 });
  const unpriced = rows.some((row) => row.cost == null);
  const breakerCount = (grid.switches ?? []).filter((item) => !item.kind || item.kind === "CB").length;
  const disconnectorCount = (grid.switches ?? []).filter((item) => item.kind === "DS").length;
  const otherSwitchCount = (grid.switches ?? []).filter((item) => !!item.kind && item.kind !== "CB" && item.kind !== "DS").length;

  return (
    <PageFrame title="Bill of materials" subtitle={`${grid.name || grid.id}  ·  Equipment on the diagram`}
      status={error ? <span className="critical" role="alert">Costs could not be loaded: {error}</span> : !bom ? (solverStatus === "ready" ? "Loading costs…" : "Costs load once the solver is ready.") : ""}
      note={bom && <>Rates come from {activePack?.title ?? packId}. Check them before you quote.{unpriced && " Lines marked “Not priced” are left out of the total."}</>}
      figures={[
        { label: "Busbars", value: String((grid.buses ?? []).filter((bus) => bus.kind !== "node").length) },
        { label: "Connection points", value: String((grid.buses ?? []).filter((bus) => bus.kind === "node").length) },
        { label: "Transformers", value: String((grid.transformers?.length ?? 0) + (grid.transformers3w?.length ?? 0)) },
        { label: "Breakers", value: String(breakerCount) },
        ...(disconnectorCount ? [{ label: "Disconnectors", value: String(disconnectorCount) }] : []),
        ...(otherSwitchCount ? [{ label: "Other switches", value: String(otherSwitchCount) }] : []),
      ]}>
      <Card title="Equipment schedule" tools={<>
        <select aria-label="Currency" value={bomCurrency || bom?.currency || ""} onChange={(event) => setBomCurrency(event.target.value)}>{!bomCurrency && !bom && <option value="">Currency</option>}{packCurrencies.map((code) => <option key={code}>{code}</option>)}</select>
        <button type="button" className="toolbar-btn" disabled={busy} onClick={() => void exportBomFile("xlsx")}>Export XLSX</button>
        <button type="button" className="toolbar-btn" disabled={busy} onClick={() => void exportBomFile("csv")}>Export CSV</button>
      </>}>
        <table className="bom-table">
          <thead><tr><th>Equipment</th><th>Quantity</th><th>Rating / description</th><th className="r">Material</th><th className="r">Installation</th><th className="r">Total{bom ? `, ${bom.currency}` : ""}</th></tr></thead>
          <tbody>{rows.map((row) => <tr key={row.key}><td>{row.label}</td><td>{row.quantity}</td><td className="wrap">{row.description}</td>
            {row.cost ? <><td className="r">{money(row.cost.material)}</td><td className="r">{money(row.cost.installation)}</td><td className="r">{money(row.cost.total)}</td></> : <><td /><td /><td className="r dim">{bom ? "Not priced" : ""}</td></>}
          </tr>)}</tbody>
          {bom && <tfoot><tr><td colSpan={3}>Total</td><td className="r">{money(bom.totals.material)}</td><td className="r">{money(bom.totals.installation)}</td><td className="r">{money(bom.totals.grand_total)}</td></tr></tfoot>}
        </table>
      </Card>
    </PageFrame>
  );
}
