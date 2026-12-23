import { useApp } from "../app/controller";

export function StandardsPanel() {
  const {
    activePack,
    applyPack,
    busy,
    catalogHits,
    catalogKind,
    catalogQuery,
    packId,
    packInfos,
    packsFromSolver,
    refreshPacks,
    searchCatalog,
    select,
    setCatalogKind,
    setCatalogQuery,
  } = useApp();

  return (
    <section className="pack-manager-section" id="sec-setup">
      <div className="section-heading"><span>STANDARDS PACKS</span><button className="mini-button" onClick={() => void refreshPacks()} title="Re-read packs from the solver">↻</button></div>
      <div className="pack-list">{packInfos.map((pack) => (
        <button key={pack.id} className={`pack-row ${pack.id === packId ? "active" : ""}`} onClick={() => applyPack(pack)}>
          <span className="pack-row-title">{pack.title}</span>
          <span className="pack-row-meta">{pack.id}{pack.version ? ` · v${pack.version}` : ""}{pack.sha256 ? ` · #${pack.sha256.slice(0, 8)}` : ""}{pack.currencies?.length ? ` · ${pack.currencies.join("/")}` : ""}</span>
        </button>
      ))}</div>
      <div className="pack-manager-note">{packsFromSolver ? "Loaded from solver · click to activate" : "Solver offline — built-in list"}{activePack?.sha256 ? ` · active #${activePack.sha256.slice(0, 8)}` : ""}</div>
      <label className="study-field"><span>Catalog search</span><input value={catalogQuery} onChange={(event) => setCatalogQuery(event.target.value)} placeholder="e.g. 95 mm² cable, MCCB, Dyn11…" onKeyDown={(event) => { if (event.key === "Enter") void searchCatalog(); }} /></label>
      <label className="study-field"><span>Catalog kind</span><select value={catalogKind} onChange={(event) => setCatalogKind(event.target.value)}><option value="">All kinds</option>{["cables", "transformers", "breakers", "inverters", "generators", "storage", "shunts"].map((kind) => <option key={kind} value={kind}>{kind}</option>)}</select></label>
      <div className="study-file-actions">
        <button disabled={busy} onClick={() => void searchCatalog()}>Search catalog</button>
      </div>
      {catalogHits.length > 0 && <div>{catalogHits.map((hit, index) => (
        <button key={`${String(hit.id ?? "hit")}-${index}`} className="pack-row" title={JSON.stringify(hit)} onClick={() => select(hit.id as string)}>
          <span className="pack-row-title">{String(hit.id ?? "—")}</span>
          <span className="pack-row-meta">{String(hit.kind ?? "")} · {String(hit.name ?? "")}</span>
        </button>))}</div>}
      {catalogHits.length === 0 && <div className="pack-manager-note">Search the active pack catalog (cables, transformers, breakers…); click a hit to select it in the project if it matches an element id.</div>}
    </section>
  );
}
