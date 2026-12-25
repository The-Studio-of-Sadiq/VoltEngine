import { useApp } from "../app/controller";
import { lineConstantNumberField } from "../app/helpers";
import {
  andesRuntimeLabel,
  LINE_CONSTANT_PRESETS,
  type LineConstantsForm,
} from "../model/studies";

export function LineConstantsPanel() {
  const { lineConstants, setLineConstants, updateLineConstantsField, updateLineConstantsPosition } = useApp();

  return (
    <>
      <div className="study-controls">
        <label className="study-field"><span>Kind</span>
          <select value={lineConstants.kind} onChange={(event) => setLineConstants({ ...lineConstants, kind: event.target.value as LineConstantsForm["kind"] })}>
            <option value="overhead">overhead</option>
            <option value="cable">cable</option>
          </select>
        </label>
        <button className="toolbar-btn" onClick={() => setLineConstants(LINE_CONSTANT_PRESETS.overhead)}>Preset: 11 kV ACSR</button>
        <button className="toolbar-btn" onClick={() => setLineConstants(LINE_CONSTANT_PRESETS.cable)}>Preset: 95 mm² XLPE</button>
      </div>
      {lineConstants.kind === "overhead" ? (
        <div className="study-controls">
          {lineConstantNumberField("Frequency (Hz)", lineConstants.frequency_hz, (next) => updateLineConstantsField("frequency_hz", next))}
          {lineConstantNumberField("Conductor radius (m)", lineConstants.conductor_radius_m, (next) => updateLineConstantsField("conductor_radius_m", next))}
          {lineConstantNumberField("GMR (m)", lineConstants.gmr_m, (next) => updateLineConstantsField("gmr_m", next))}
          {lineConstantNumberField("Resistance (Ω/km)", lineConstants.resistance_ohm_per_km, (next) => updateLineConstantsField("resistance_ohm_per_km", next))}
          {lineConstantNumberField("Earth resistivity (Ω·m)", lineConstants.earth_resistivity_ohm_m, (next) => updateLineConstantsField("earth_resistivity_ohm_m", next))}
          {lineConstantNumberField("Temperature (°C)", lineConstants.temperature_c, (next) => updateLineConstantsField("temperature_c", next))}
          {lineConstantNumberField("Reference temp (°C)", lineConstants.reference_temperature_c, (next) => updateLineConstantsField("reference_temperature_c", next))}
          {lineConstantNumberField("Temp coefficient (1/°C)", lineConstants.temp_coefficient_per_c, (next) => updateLineConstantsField("temp_coefficient_per_c", next))}
          {lineConstants.positions.map((_, index) => (
            <span key={index}>
              {lineConstantNumberField(`Phase ${index + 1} x (m)`, lineConstants.positions[index]?.[0] ?? null, (next) => updateLineConstantsPosition(index, 0, next ?? (lineConstants.positions[index]?.[0] ?? 0)))}
              {lineConstantNumberField(`Phase ${index + 1} y (m)`, lineConstants.positions[index]?.[1] ?? null, (next) => updateLineConstantsPosition(index, 1, next ?? (lineConstants.positions[index]?.[1] ?? 0)))}
            </span>
          ))}
        </div>
      ) : (
        <div className="study-controls">
          {lineConstantNumberField("Frequency (Hz)", lineConstants.frequency_hz, (next) => updateLineConstantsField("frequency_hz", next))}
          {lineConstantNumberField("Conductor area (mm²)", lineConstants.conductor_area_mm2, (next) => updateLineConstantsField("conductor_area_mm2", next))}
          {lineConstantNumberField("Insulation thickness (m)", lineConstants.insulation_thickness_m, (next) => updateLineConstantsField("insulation_thickness_m", next))}
          {lineConstantNumberField("Relative permittivity", lineConstants.relative_permittivity, (next) => updateLineConstantsField("relative_permittivity", next))}
          {lineConstantNumberField("Resistance at reference (Ω/km)", lineConstants.resistance_ohm_per_km_at_reference, (next) => updateLineConstantsField("resistance_ohm_per_km_at_reference", next))}
          {lineConstantNumberField("Temperature (°C)", lineConstants.temperature_c, (next) => updateLineConstantsField("temperature_c", next))}
          {lineConstantNumberField("Reference temp (°C)", lineConstants.reference_temperature_c, (next) => updateLineConstantsField("reference_temperature_c", next))}
          {lineConstantNumberField("Temp coefficient (1/°C)", lineConstants.temp_coefficient_per_c, (next) => updateLineConstantsField("temp_coefficient_per_c", next))}
        </div>
      )}
    </>
  );
}

export function AndesPanel() {
  const { andesBusy, andesStatus, installAndesRuntime, refreshAndesStatus, removeAndesRuntime } = useApp();

  return (
    <div className="andes-runtime-panel">
      <div className="section-heading"><span>ANDES runtime</span><span className="eyebrow">GPL engine · external</span></div>
      <div className="pack-manager-note">
        {andesStatus ? andesRuntimeLabel(andesStatus) : "Status unavailable (solver offline — start the app or retry)."}
        {andesStatus?.runtime_python ? <><br />Python: <span className="mono">{andesStatus.runtime_python}</span></> : null}
        {andesStatus?.base_python ? <><br />Base Python for install: <span className="mono">{andesStatus.base_python}</span></> : null}
        {andesStatus && !andesStatus.runtime_python && !andesStatus.in_process ? <><br />Install creates a venv at <span className="mono">{andesStatus.default_dir}</span> and downloads ANDES from PyPI (needs Python 3.12+ on PATH or <span className="mono">VOLTENGINE_ANDES_BASE_PYTHON</span>).</> : null}
        {andesStatus?.install.message ? <><br />{andesStatus.install.message}</> : null}
        {andesStatus?.messages.length ? <>{andesStatus.messages.map((message) => <span key={message}><br />{message}</span>)}</> : null}
      </div>
      <div className="study-file-actions">
        <button disabled={andesBusy || andesStatus?.install.state === "running"} onClick={() => void refreshAndesStatus()}>Refresh status</button>
        <button disabled={andesBusy || andesStatus?.install.state === "running" || !!andesStatus?.runtime_python} onClick={() => void installAndesRuntime()}>Install ANDES runtime</button>
        <button disabled={andesBusy || andesStatus?.install.state === "running" || !andesStatus?.runtime_python} onClick={() => void removeAndesRuntime()}>Remove ANDES runtime</button>
      </div>
    </div>
  );
}

export function DynScenariosPanel() {
  const {
    activeDynScenario,
    deleteDynScenario,
    dynScenarioName,
    dynScenarios,
    saveDynScenarioFromTarget,
    setActiveDynScenario,
    setDynScenarioName,
  } = useApp();

  return (
    <div className="dynamics-scenarios-panel">
      <div className="section-heading"><span>Dynamics scenarios</span><span className="eyebrow">saved fault events</span></div>
      <label className="study-field"><span>Scenario name</span><input value={dynScenarioName} onChange={(event) => setDynScenarioName(event.target.value)} placeholder="Auto: bus + time if blank" aria-label="Dynamics scenario name" /></label>
      <div className="study-file-actions">
        <button onClick={saveDynScenarioFromTarget}>Save target-bus fault</button>
      </div>
      {dynScenarios.length === 0
        ? <div className="pack-manager-note">No saved scenarios. The stability studies use a fault at the target bus (1.00–1.15 s, z 0.05).</div>
        : dynScenarios.map((scenario) => (
          <div className="study-file-actions" key={scenario.name}>
            <label><input type="radio" name="dyn-scenario" checked={activeDynScenario === scenario.name} onChange={() => setActiveDynScenario(scenario.name)} /> {scenario.name} ({scenario.events.map((e) => `${e.bus} ${e.t_on}–${e.t_off}s`).join(", ")})</label>
            <button onClick={() => deleteDynScenario(scenario.name)} aria-label={`Delete scenario ${scenario.name}`}>Delete</button>
          </div>
        ))}
      <label className="study-field"><span>Active scenario</span><select value={activeDynScenario} onChange={(event) => setActiveDynScenario(event.target.value)} aria-label="Active dynamics scenario"><option value="">Target-bus fault (default)</option>{dynScenarios.map((s) => <option key={s.name} value={s.name}>{s.name}</option>)}</select></label>
    </div>
  );
}
