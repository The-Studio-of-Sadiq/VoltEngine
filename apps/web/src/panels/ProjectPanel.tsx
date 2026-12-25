import { useApp } from "../app/controller";

export function ProjectPanel() {
  const {
    activateScenario,
    createProject,
    createScenarioFromGrid,
    grid,
    installPackFromSource,
    newScenarioName,
    openProjectScenario,
    openSearchMatch,
    packForce,
    packSource,
    projectBusy,
    projectQuery,
    projectSearch,
    projectSummary,
    refreshProjectSummary,
    removeScenario,
    rollbackInstalledPack,
    runProjectSearch,
    saveToActiveScenario,
    setNewScenarioName,
    setPackForce,
    setPackSource,
    setProjectQuery,
    voltProjectDir,
  } = useApp();

  return (
    <details className="project-section side-details" id="sec-project" open>
      <summary className="section-heading"><span>Project</span><span className="eyebrow">{voltProjectDir ? "Folder" : "No folder"}</span></summary>
      {!voltProjectDir && <div className="pack-manager-note">Open a file inside a .volt project folder to browse scenarios.</div>}
      {voltProjectDir && !projectSummary && <>
        <div className="pack-manager-note">Not a VoltEngine project yet.</div>
        <div className="project-actions">
          <button disabled={projectBusy} onClick={() => void createProject()}>Create project</button>
        </div>
      </>}
      {voltProjectDir && projectSummary && <div className="project-explorer">
        <div className="project-name-small">{projectSummary.name}</div>
        <div className="project-pack-line">{projectSummary.pack.id
          ? <>Pack pin: <span className="mono">{projectSummary.pack.id}</span>{projectSummary.pack.version ? ` · v${projectSummary.pack.version}` : ""}{projectSummary.pack.sha256 ? ` · #${projectSummary.pack.sha256.slice(0, 8)}` : ""}</>
          : "No pack pinned"}</div>
        <div className="project-scenarios">
          {projectSummary.scenarios.map((scenario) => {
            const isActive = scenario.id === projectSummary.active_scenario;
            return <div className="project-scenario-row" key={scenario.id}>
              <div className="project-scenario-main">
                <span className="project-scenario-name">{scenario.name || scenario.id}{isActive && <span className="project-active-marker">active</span>}</span>
                <span className="project-scenario-meta">{scenario.error
                  ? <span className="project-scenario-error">{scenario.error}</span>
                  : `${scenario.buses ?? 0} buses · ${scenario.loads ?? 0} loads · ${scenario.lines ?? 0} lines · ${scenario.transformers ?? 0} transformers`}</span>
              </div>
              <div className="project-scenario-buttons">
                <button disabled={projectBusy} onClick={() => void openProjectScenario(scenario.id)}>Open</button>
                {!isActive && <button disabled={projectBusy} onClick={() => void activateScenario(scenario.id)}>Set active</button>}
                <button disabled={projectBusy || projectSummary.scenarios.length <= 1} onClick={() => void removeScenario(scenario.id)}>Delete</button>
              </div>
            </div>;
          })}
          {projectSummary.scenarios.length === 0 && <div className="pack-manager-note">No scenarios yet — save the current grid as the first one below.</div>}
        </div>
        <div className="project-actions">
          <button disabled={projectBusy || !projectSummary.active_scenario} onClick={() => void saveToActiveScenario()}>Save grid to active scenario</button>
          <button disabled={projectBusy} onClick={() => void refreshProjectSummary()}>Refresh</button>
        </div>
        <div className="project-new-scenario">
          <input type="text" placeholder="New scenario name" value={newScenarioName} onChange={(event) => setNewScenarioName(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void createScenarioFromGrid(); }} aria-label="New scenario name" />
          <button disabled={projectBusy} onClick={() => void createScenarioFromGrid()}>New scenario</button>
        </div>
      </div>}
      <form
        className="project-search"
        onSubmit={(event) => {
          event.preventDefault();
          void runProjectSearch();
        }}
      >
        <input
          id="project-search-input"
          type="text"
          placeholder="Search project elements"
          value={projectQuery}
          onChange={(event) => setProjectQuery(event.target.value)}
          aria-label="Search project elements"
        />
        <button type="submit" disabled={projectBusy}>Search</button>
      </form>
      {projectSearch && <div className="project-search-results">
        {projectSearch.matches.length === 0 && <div className="project-search-empty">No matches for “{projectSearch.query}”.</div>}
        {projectSearch.matches.slice(0, 15).map((match, index) => {
          const sameGrid = !match.scenario_id || !voltProjectDir || match.scenario_id === projectSummary?.active_scenario;
          const missingLocalDiagram = sameGrid && match.list === "diagrams" && !(grid.diagrams ?? []).some((diagram) => diagram.id === match.id);
          const missingLocalSubstation = sameGrid && match.list === "substations" && !(grid.substations ?? []).some((sub) => sub.id === match.id);
          const label = `${match.scenario_id ?? "current"} · ${match.list} · ${match.id} — ${match.name || match.id}`;
          return missingLocalDiagram || missingLocalSubstation ? (
            <div className="project-search-row" key={`${match.scenario_id ?? ""}-${match.list}-${match.id}-${index}`}>
              {label}
            </div>
          ) : (
            <button
              type="button"
              className="project-search-row"
              key={`${match.scenario_id ?? ""}-${match.list}-${match.id}-${index}`}
              onClick={() => void openSearchMatch(match)}
            >
              {label}
            </button>
          );
        })}
        {(projectSearch.truncated || projectSearch.matches.length > 15) && <div className="project-search-more">+ more matches — refine your query</div>}
      </div>}
      <div className="pack-install-block">
        <div className="pack-install-title">Standards pack</div>
        <div className="pack-install-row">
          <input type="text" placeholder="Pack folder or .zip path" value={packSource} onChange={(event) => setPackSource(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void installPackFromSource(); }} aria-label="Pack source path" />
        </div>
        <label className="pack-force-label"><input type="checkbox" checked={packForce} onChange={(event) => setPackForce(event.target.checked)} /> Replace existing (force)</label>
        <div className="project-actions">
          <button disabled={projectBusy || !packSource.trim()} onClick={() => void installPackFromSource()}>Install pack</button>
          <button disabled={projectBusy || !(projectSummary?.pack.id || projectSummary?.installed_packs?.[0]?.id)} onClick={() => void rollbackInstalledPack()}>Roll back</button>
        </div>
        {projectSummary?.installed_packs?.length ? <div className="pack-manager-note">Installed: {projectSummary.installed_packs.map((pack) => pack.id).join(", ")}</div> : null}
      </div>
    </details>
  );
}
