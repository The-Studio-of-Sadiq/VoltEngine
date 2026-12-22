import { useApp } from "../app/controller";

export function OutputsPanel() {
  const {
    bomCurrency,
    busy,
    downloadDocx,
    exportBomFile,
    exportDxf,
    exportRaw,
    exportReport,
    exportReportPdf,
    exportXlsx,
    generateBom,
    libraryKind,
    libraryPath,
    packCurrencies,
    rateInstallationCost,
    rateItemId,
    rateMaterialCost,
    ratePackDir,
    runDashboard,
    runLibrary,
    setBomCurrency,
    setLibraryKind,
    setLibraryPath,
    setRateInstallationCost,
    setRateItemId,
    setRateMaterialCost,
    setRatePackDir,
    t,
    updatePackRate,
  } = useApp();

  return (
    <section className="pack-manager-section" id="sec-outputs">
      <div className="section-heading"><span>{t("panel.outputs", "Outputs")}</span><span className="eyebrow">from active pack</span></div>
      <label className="study-field"><span>BOM currency</span><select value={bomCurrency} onChange={(event) => setBomCurrency(event.target.value)}><option value="">Pack default</option>{packCurrencies.map((currency) => <option key={currency} value={currency}>{currency}</option>)}</select></label>
      <div className="study-file-actions">
        <button disabled={busy} onClick={() => void generateBom()}>Bill of materials</button>
        <button disabled={busy} onClick={() => void exportBomFile("xlsx")}>BOM (XLSX)</button>
        <button disabled={busy} onClick={() => void exportBomFile("csv")}>BOM (CSV)</button>
        <button disabled={busy} onClick={() => void exportReport()}>Report (HTML)</button>
        <button disabled={busy} onClick={() => void runDashboard()} title="Pass/fail checks from the active pack rules (load flow + short circuit)">Dashboard</button>
        <button disabled={busy} onClick={() => void exportReportPdf()}>Report (PDF)</button>
        <button disabled={busy} onClick={() => void downloadDocx()}>Report (DOCX)</button>
        <button disabled={busy} onClick={() => void exportRaw()}>PSS/E RAW</button>
        <button disabled={busy} onClick={() => void exportDxf()} title="SLD layout as DXF">DXF</button>
        <button disabled={busy} onClick={() => void exportXlsx()}>Results (XLSX)</button>
      </div>
      <label className="study-field"><span>Pack dir</span><input value={ratePackDir} onChange={(event) => setRatePackDir(event.target.value)} placeholder="Pack directory path on this machine" /></label>
      <label className="study-field"><span>Rate item id</span><input value={rateItemId} onChange={(event) => setRateItemId(event.target.value)} placeholder="Rate-card item id" /></label>
      <label className="study-field"><span>Material cost</span><input type="number" step="any" value={rateMaterialCost} onChange={(event) => setRateMaterialCost(event.target.value)} /></label>
      <label className="study-field"><span>Installation cost</span><input type="number" step="any" value={rateInstallationCost} onChange={(event) => setRateInstallationCost(event.target.value)} /></label>
      <div className="study-file-actions">
        <button disabled={busy || !ratePackDir.trim() || !rateItemId.trim()} onClick={() => void updatePackRate()}>Update rate</button>
      </div>
      <div className="pack-manager-note">Updates one rate-card item in the pack directory on the solver machine (BOM currency above, else the pack default). The pack list does not expose server paths, so enter the directory explicitly.</div>
      <label className="study-field"><span>Library file</span><input value={libraryPath} onChange={(event) => setLibraryPath(event.target.value)} placeholder="Path to .json/.csv library file" /></label>
      <label className="study-field"><span>Library kind</span><select value={libraryKind} onChange={(event) => setLibraryKind(event.target.value)}>{["cables", "transformers", "breakers", "inverters"].map((kind) => <option key={kind} value={kind}>{kind}</option>)}</select></label>
      <div className="study-file-actions">
        <button disabled={busy || !ratePackDir.trim() || !libraryPath.trim()} onClick={() => void runLibrary("export")}>Export library</button>
        <button disabled={busy || !ratePackDir.trim() || !libraryPath.trim()} onClick={() => void runLibrary("import")}>Import library</button>
      </div>
      <div className="pack-manager-note">Team catalog library (JSON/CSV): export writes the pack's records; import merges validated records into that catalog (existing ids skipped).</div>
    </section>
  );
}
