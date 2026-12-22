import { useApp } from "../app/controller";
import { applyAutofixPatch, autofixPatch } from "../app/helpers";

export function AiPanel() {
  const {
    autofixSuggestions,
    busy,
    chatDraft,
    chatLog,
    generateGridFromPrompt,
    llmApiKey,
    llmBaseUrl,
    llmModel,
    log,
    pendingGrid,
    replaceGrid,
    runAutofix,
    runNarrate,
    runRagAsk,
    sendChat,
    setChatDraft,
    setLlmApiKey,
    setLlmBaseUrl,
    setLlmModel,
    setPendingGrid,
    updateGrid,
  } = useApp();

  return (
    <section className="pack-manager-section" id="sec-ai">
      <div className="section-heading"><span>AI assistant</span><span className="eyebrow">BYOK · G1/G3–G6</span></div>
      <p className="pack-manager-note">Bring your own provider (OpenAI-compatible: OpenAI, Ollama <code>http://localhost:11434/v1</code>, vLLM, LiteLLM). The key is sent only to the local sidecar per request and never stored. Without provider settings, narration/auto-fix fall back to the built-in rule-based explainer.</p>
      <label className="study-field"><span>Base URL</span><input value={llmBaseUrl} onChange={(event) => setLlmBaseUrl(event.target.value)} placeholder="https://api.openai.com/v1" /></label>
      <label className="study-field"><span>Model</span><input value={llmModel} onChange={(event) => setLlmModel(event.target.value)} placeholder="gpt-4o-mini / llama3.1" /></label>
      <label className="study-field"><span>API key</span><input type="password" value={llmApiKey} onChange={(event) => setLlmApiKey(event.target.value)} placeholder="sk-… (optional for local providers)" /></label>
      <textarea className="script-editor" value={chatDraft} onChange={(event) => setChatDraft(event.target.value)} rows={3} aria-label="Describe a grid or ask a question" placeholder="e.g. 11/0.4 kV factory with 100 kW load and rooftop PV" />
      <div className="study-file-actions">
        <button disabled={busy || !chatDraft.trim()} onClick={() => void sendChat()}>Send chat</button>
        <button disabled={busy || !chatDraft.trim()} onClick={() => void generateGridFromPrompt()}>Generate grid (preview)</button>
        <button disabled={busy || !chatDraft.trim()} onClick={() => void runRagAsk()}>Ask pack</button>
        <button disabled={busy} onClick={() => void runNarrate()}>Narrate report</button>
        <button disabled={busy} onClick={() => void runAutofix()}>Suggest fixes</button>
      </div>
      {pendingGrid && (
        <div className="study-file-actions">
          <span>Generated grid pending:</span>
          <button disabled={busy} onClick={() => { replaceGrid(pendingGrid); setPendingGrid(null); log("success", "Generated grid inserted on the canvas."); }}>Apply generated grid</button>
          <button disabled={busy} onClick={() => setPendingGrid(null)}>Discard</button>
        </div>
      )}
      {chatLog.length > 0 && <pre className="script-output">{chatLog.join("\n")}</pre>}
      {autofixSuggestions.length > 0 && (
        <div>
          {autofixSuggestions.map((suggestion, index) => {
            const patch = autofixPatch(suggestion);
            return (
              <div className="study-file-actions" key={`${suggestion.element_id ?? "?"}-${index}`}>
                <span>{suggestion.element_id ?? "?"}: {suggestion.issue ?? ""}</span>
                {patch
                  ? <button className="mini-button" disabled={busy} aria-label={`Apply autofix for ${patch.elementId}`} onClick={() => { updateGrid((model) => applyAutofixPatch(model, suggestion)); log("success", `Autofix applied to ${patch.elementId} (undo with Ctrl Z).`); }}>Apply</button>
                  : <span className="pack-manager-note">preview only (prose suggestion)</span>}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
