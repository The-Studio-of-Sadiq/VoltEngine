import { useApp } from "../app/controller";

const SOLVER = { ready: "Solver ready", warming: "Solver warming up…", starting: "Solver starting…", offline: "Solver offline" } as const;

export function StatusBar() {
  const { activePack, dirty, grid, packId, setDrawer, solverStatus } = useApp();
  return (
    <footer className="statusbar">
      <span className={solverStatus === "offline" ? "critical" : ""}>{SOLVER[solverStatus]}</span>
      <button type="button" onClick={() => setDrawer("packs")} title="Change standards pack">{activePack?.title ?? packId}</button>
      <span>{grid.frequency_hz ?? activePack?.frequency_hz ?? 50} Hz, {grid.sn_mva ?? 100} MVA base</span>
      <span className="right">{dirty ? "Unsaved changes" : "Saved"}</span>
    </footer>
  );
}
