import { useApp } from "../app/controller";
import { useZoom } from "../canvas/zoom";

export function StatusBar() {
  const { activePack, dirty, grid, logs, packId, page, setDrawer, showPage } = useApp();
  const zoom = useZoom((state) => state.zoom);
  const latest = logs[logs.length - 1];
  return (
    <footer className="statusbar">
      <button type="button" onClick={() => setDrawer("ai")} title="The assistant shows its changes for approval first">AI: asks first</button>
      <button type="button" className="strong" onClick={() => setDrawer("packs")} title="Change standards pack">{activePack?.title ?? packId}</button>
      <span className={`dot${dirty ? " amber" : ""}`}>{dirty ? "Unsaved changes" : "Saved"}</span>
      {latest && <button type="button" className={`latest ${latest.level}`} title="Open the log" onClick={() => showPage("log")}>{latest.text}</button>}
      <span className="right">{grid.frequency_hz ?? activePack?.frequency_hz ?? 50} Hz, {grid.sn_mva ?? 100} MVA base</span>
      {!page && <span>{Math.round(zoom * 100)}%</span>}
    </footer>
  );
}
