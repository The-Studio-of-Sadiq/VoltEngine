import { useApp } from "../app/controller";
import { formatDiffValue } from "../app/helpers";
import { gitStatusLine } from "../model/packs";

export function GitPanel() {
  const {
    createBranch,
    gitBranchToSwitch,
    gitBranches,
    gitBusy,
    gitCommit,
    gitDiff,
    gitInit,
    gitStatus,
    grid,
    newBranchName,
    projectFolder,
    select,
    selectSubstationOnOverview,
    setActiveDiagram,
    setNewBranchName,
    setSelectedGitBranch,
    showGitDiff,
    switchGitBranch,
  } = useApp();

  const rowAction = (entry: { list: string; id: string }): (() => void) | null => {
    if (entry.list === "diagrams") {
      return (grid.diagrams ?? []).some((diagram) => diagram.id === entry.id) ? () => setActiveDiagram(entry.id) : null;
    }
    if (entry.list === "substations") {
      return (grid.substations ?? []).some((sub) => sub.id === entry.id)
        ? () => selectSubstationOnOverview(entry.id)
        : null;
    }
    return () => select(entry.id);
  };

  const renderDiffRow = (key: string, label: string, onClick: (() => void) | null) =>
    onClick ? (
      <button type="button" className="git-diff-row" key={key} onClick={onClick}>
        {label}
      </button>
    ) : (
      <div className="git-diff-row" key={key}>
        {label}
      </div>
    );

  return (
    <details className="git-section side-details" id="sec-git">
      <summary className="section-heading"><span>Project Git</span><span className="eyebrow">{projectFolder ? "Folder" : "No file path"}</span></summary>
      <div className="git-status-line">{gitStatusLine(gitStatus)}</div>
      {projectFolder ? <div className="git-actions">
        <button disabled={gitBusy || gitStatus?.is_repo} onClick={() => void gitInit()}>Init repo</button>
        <button disabled={gitBusy || !gitStatus?.is_repo} onClick={() => void gitCommit()}>Commit snapshot</button>
      </div> : <div className="pack-manager-note">Open or save a file in the desktop app to version its folder with Git.</div>}
      {projectFolder && <div className="git-branch-controls">
        <div className="git-branch-row">
          <select
            value={gitBranchToSwitch}
            disabled={gitBusy || !gitBranches || gitBranches.branches.length === 0}
            onChange={(event) => setSelectedGitBranch(event.target.value)}
            aria-label="Git branch"
          >
            {(gitBranches?.branches ?? []).map((branch) => (
              <option key={branch.name} value={branch.name}>{branch.name}{branch.current ? " (current)" : ""}</option>
            ))}
          </select>
          <button disabled={gitBusy || !gitBranchToSwitch} onClick={() => void switchGitBranch()}>Switch</button>
        </div>
        <div className="git-branch-row">
          <input
            type="text"
            placeholder="New branch name"
            value={newBranchName}
            onChange={(event) => setNewBranchName(event.target.value)}
            onKeyDown={(event) => { if (event.key === "Enter") void createBranch(); }}
            aria-label="New branch name"
          />
          <button disabled={gitBusy || !newBranchName.trim()} onClick={() => void createBranch()}>Create branch</button>
        </div>
        <div className="git-actions">
          <button disabled={gitBusy || !gitStatus?.is_repo} onClick={() => void showGitDiff()}>Show changes vs HEAD</button>
        </div>
      </div>}
      {gitDiff && <div className="git-diff">
        {gitDiff.files.length === 0 && gitDiff.new_files.length === 0 && <div className="git-diff-empty">No changes vs HEAD.</div>}
        {gitDiff.files.map((fileEntry, fileIndex) => (
          <div className="git-diff-file" key={`${fileEntry.file}-${fileIndex}`}>
            <div className="git-diff-file-name">{fileEntry.file}{fileEntry.deleted ? " (deleted)" : ""}</div>
            {fileEntry.diff?.summary && <div className="git-diff-summary">{fileEntry.diff.summary}</div>}
            {fileEntry.deleted && <div className="git-diff-row">Deleted file</div>}
            {!fileEntry.deleted && fileEntry.diff && <>
              {Object.entries(fileEntry.diff.grid_changes ?? {}).map(([field, change]) => (
                <div className="git-diff-row" key={`grid-${field}`}>{field}: {formatDiffValue(change.old)} → {formatDiffValue(change.new)}</div>
              ))}
              {(fileEntry.diff.added ?? []).map((entry, index) =>
                renderDiffRow(
                  `added-${entry.list}-${entry.id}-${index}`,
                  `${entry.id} (${entry.list}): added${entry.name ? ` — ${entry.name}` : ""}`,
                  rowAction(entry),
                ),
              )}
              {(fileEntry.diff.removed ?? []).map((entry, index) => (
                <div className="git-diff-row" key={`removed-${entry.list}-${entry.id}-${index}`}>
                  {entry.id} ({entry.list}): removed{entry.name ? ` — ${entry.name}` : ""}
                </div>
              ))}
              {(fileEntry.diff.changed ?? []).flatMap((entry, entryIndex) => {
                const action = rowAction(entry);
                const changes = Object.entries(entry.changes ?? {});
                if (changes.length === 0) {
                  return [
                    renderDiffRow(
                      `changed-${entry.list}-${entry.id}-${entryIndex}`,
                      `${entry.id} (${entry.list}): (moved)`,
                      action,
                    ),
                  ];
                }
                return changes.map(([param, change]) =>
                  renderDiffRow(
                    `changed-${entry.list}-${entry.id}-${entryIndex}-${param}`,
                    `${entry.id} (${entry.list}): ${param} ${formatDiffValue(change.old)} → ${formatDiffValue(change.new)}${entry.moved ? " (moved)" : ""}`,
                    action,
                  ),
                );
              })}
            </>}
          </div>
        ))}
        {gitDiff.new_files.map((file, index) => (
          <div className="git-diff-row" key={`new-${file}-${index}`}>New file: {file}</div>
        ))}
      </div>}
    </details>
  );
}
