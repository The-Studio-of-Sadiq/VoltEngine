import { useApp } from "../app/controller";

export function ScriptPanel() {
  const { busy, runScript, scriptCode, scriptOutput, setScriptCode } = useApp();

  return (
    <section className="pack-manager-section" id="sec-script">
      <div className="section-heading"><span>Python script</span><span className="eyebrow">B5 terminal</span></div>
      <p className="pack-manager-note">Runs on the solver machine against a copy of the active grid. Available: <code>grid</code>, <code>run_load_flow(grid)</code>, <code>run_short_circuit(grid)</code>, <code>explain_grid(grid)</code>; imports limited to <code>voltengine.*</code>, <code>math</code>, <code>json</code>, <code>statistics</code>. Mutations to <code>grid</code> are applied to the canvas afterwards.</p>
      <textarea className="script-editor" value={scriptCode} onChange={(event) => setScriptCode(event.target.value)} rows={6} spellCheck={false} aria-label="Python script" />
      <div className="study-file-actions">
        <button disabled={busy || !scriptCode.trim()} onClick={() => void runScript()}>Run script</button>
      </div>
      {scriptOutput && <pre className="script-output">{scriptOutput}</pre>}
    </section>
  );
}
