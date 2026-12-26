# VoltEngine

An open-source, AI-native, local-first **power systems IDE**. Draw a single-line diagram, run
deterministic power-system studies, check the results against a pluggable regional
**Standards Pack**, and export a multi-currency BOM and a compliance report.

> Status: **pre-alpha** (December 2026). VoltGrid v1.1; all 34 validation cases
> passing. See `docs/` for the full product spec.

## What it can do today

| Area | Studies and checks |
|---|---|
| Steady state | AC load flow, DC load flow, unbalanced three-phase load flow (cross-checked against OpenDSS), OPF and security-constrained OPF, contingency (N-1), time series, PV/QV curves, sensitivities, hosting capacity |
| Faults | IEC 60909 (3-phase, 1-phase, 2-phase) and ANSI C37.010 E/X (first-cycle and interrupting duty, 30-cycle), including 3-winding transformers and motor contributions; breaker duty report |
| Protection and safety | Arc flash (IEEE 1584) and labels, TCC, IEEE 80-2013 earthing grid design, motor starting, cable sizing |
| DC systems | IEEE 485 battery sizing (section method with the maker's Kt table), IEEE 946 charger sizing, DC voltage drop and fault current |
| Reliability | Distribution reliability (FMECA with protection zones and normally-open ties, IEEE 1366 SAIFI/SAIDI/CAIDI/ENS) |
| Power quality | Harmonics, IEEE 519 compliance |
| Dynamics | Classical-model transient stability (RMS); ANDES through a separate runtime (`tools/andes_runtime/install.ps1`) |
| Exchange | PSS/E RAW v33+ import and v36 export (incl. 3-winding), CGMES import, DXF import/export, pandapower, PDF/DOCX/XLSX reports |

How the numbers are checked: [docs/validation/REPORT.md](docs/validation/REPORT.md) lists every
validation case (PSS/E 36.7 reference runs, IEEE 80 Annex B, hand calculations) and its result.
Known limits: earthing uses uniform soil only; reliability is checked against hand calculations,
not yet against the published RBTS results.

## Repository layout

| Path | What it is |
|---|---|
| `core/` | Python 3.12 package `voltengine`: VoltGrid v1.1 Canonical Grid Model (additive over v1.0, see `docs/design/voltgrid-v1.1.md`), pandapower solver bridge, rule checks, FastAPI sidecar |
| `standards/` | `voltengine-standards`: pack schemas, `pack-iec-global`, `pack-ansi-us`, registry |
| `apps/web/` | React 19 + React Flow IDE (SLD canvas, inspector, results) |
| `apps/desktop/` | Tauri v2 offline desktop shell bundling `apps/web`, `standards/`, and the Python solver sidecar |
| `examples/` | Sample `.volt.json` grids |
| `docs/` | Product spec, market research, architecture, UI mockups |

## Architecture in one paragraph

Everything is stored in one **VoltGrid JSON** file (`core/src/voltengine/cgm/models.py`): buses,
branches, equipment ratings, canvas layout and the last study results, keyed by stable ids.
Solvers never own the data: an in-memory compiler turns VoltGrid into a `pandapowerNet`,
runs the study, and maps results back onto the same ids. Country rules (voltage bands,
voltage-drop limits, breaker duty margins) live in Standards Packs, never in core.

## Quick start (core)

```bash
py -3.12 -m venv .venv
.venv/Scripts/pip install -e core[dev]
.venv/Scripts/pytest core
.venv/Scripts/voltengine-api          # http://127.0.0.1:8765/docs
```

## Quick start (desktop app)

```powershell
# 1. Install web + desktop dependencies and PyInstaller (once)
.\.venv\Scripts\pip install pyinstaller
cd apps\web; npm install
cd ..\desktop; npm install

# 2. Run in development mode (launches Vite + Python sidecar from .venv)
npm run dev

# 3. Package the Python sidecar & build the Windows NSIS installer
npm run sidecar
npm run build
```

See [apps/desktop/README.md](apps/desktop/README.md) for prerequisites, sidecar details, and troubleshooting.

## License

Apache-2.0. See `LICENSE`.
