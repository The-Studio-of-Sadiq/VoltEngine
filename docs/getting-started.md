# Getting started with VoltEngine

VoltEngine is a local-first, offline desktop app for power-systems studies:
you draw a single-line diagram (SLD), run deterministic studies with the
bundled Python solver, check them against a regional Standards Pack, and
export a BOM and compliance report. **No account and no internet connection
are needed** for the core workflows (the two exceptions are noted below:
GitHub Releases downloads, and optional ANDES / LLM providers).

This guide covers installation and first launch. For everything the app can
do, see the [User Guide](user-guide.md). Ready-made grids to open first are
in [sample-projects/](sample-projects/).

## 1. Install (Windows)

1. Download the NSIS installer (`VoltEngine_<version>_x64-setup.exe`) from
   the project's [GitHub Releases](https://github.com/The-Studio-of-Sadiq/VoltEngine/releases).
2. Run it. The installer is currently **unsigned** (code signing is deferred
   until a certificate is available), so Windows SmartScreen may show
   *"Windows protected your PC"*. This is expected for an unsigned
   pre-alpha build: choose **More info → Run anyway** — but only if you
   downloaded the installer from the project's own Releases page.
3. Accept the default per-user install location and finish the wizard.
   Silent install/uninstall (`/S`) is supported for managed deployments.
4. Launch **VoltEngine** from the Start menu or desktop shortcut.

macOS and Linux builds are produced unsigned by CI
(`.github/workflows/release-builds.yml`, artifacts on the Actions run);
they are not notarised/signed, so macOS Gatekeeper will likewise need a
right-click → Open on first launch. Windows is the primary, tested target.

## 2. First launch and the solver sidecar

The desktop app is a Tauri shell around the React IDE. On launch the shell
spawns the bundled Python solver (**sidecar**) automatically:

- It binds an **ephemeral `127.0.0.1` port** chosen at startup
  (overridable in dev via `VOLTENGINE_PORT`) — it never listens on your
  network interface, and you never start it yourself.
- The status pill shows *Starting solver…* → *Solver warming up…* →
  *Solver ready*. Warm-up loads the solver libraries in the background;
  studies issued during warm-up wait automatically. The first load flow
  takes a few seconds even after warm-up.
- The sidecar points at the **bundled, read-only Standards Packs**
  (`VOLTENGINE_STANDARDS`) shipped inside the app.
- Closing the app window gracefully also stops the sidecar process tree.
  If you force-kill the app in Task Manager, a sidecar process can be left
  behind — close it via the app window instead. If the sidecar dies, the
  app shows a *sidecar-terminated* message rather than failing silently.
- Sidecar and app lifecycle logs go to the Tauri log directory
  (`%LOCALAPPDATA%\org.voltengine.app\logs` on Windows) — the first place
  to look if the solver never becomes ready.

You do **not** need Python, Node, or a `.venv` on your machine for the
installed app. Those are only for running from source
(see [README](../README.md#quick-start-desktop-app)).

## 3. Optional: API token (shared / dev deployments)

The desktop sidecar binds loopback without a token by default. If you run
the Python API yourself in a shared or dev environment, you can require a
shared token:

```powershell
$env:VOLTENGINE_API_TOKEN = "choose-a-long-random-value"
.venv\Scripts\voltengine-api        # http://127.0.0.1:8765/docs
```

With the token set, every request except `GET /health` must carry the
`X-VoltEngine-Token` header. The web UI attaches the token automatically
if `localStorage["voltengine-api-token"]` is set (there is no token field
in the settings UI). Don't enable this on a single-user desktop install —
loopback-only binding is the intended protection there.

## 4. Optional: ANDES dynamics runtime (Studies tab)

Detailed RMS transient-stability studies (ANDES) are **not bundled** in the
desktop app: ANDES is GPL-3 and is deliberately kept out of the frozen
sidecar. Classical swing-equation dynamics and the EMT SMIB study work
with no extra install.

To enable ANDES:

1. Open the **Studies** section and find the ANDES runtime panel.
2. Click **Install** — it downloads ANDES from PyPI into
   `~/.voltengine/andes-runtime` using a base Python it discovers
   (`VOLTENGINE_ANDES_BASE_PYTHON` overrides discovery). This needs an
   internet connection and takes a few minutes; the panel polls progress.
3. **Remove** deletes only that app-managed runtime folder. Setting
   `VOLTENGINE_ANDES_PYTHON` points the app at your own environment instead.

The same exclusion applies to PyPSA (DER/BESS dispatch and hosting
capacity): those studies work in a Python/API install
(`pip install -e core[pypsa]`) but return *501 not available in the
packaged app* in the frozen sidecar, by design.

## 5. Where your data lives

| What | Where |
|---|---|
| Project grids | Wherever you save them: single-file `.volt.json` grids (VoltGrid JSON), or a `.volt/` project folder (`project.json`, `scenarios/`, `reports/`, `packs/`) |
| Sample projects | `docs/sample-projects/` in the repo (open with File → Open) |
| Standards Packs | Bundled read-only in the install dir; per-project copies can be pinned/installed into a `.volt/` project's `packs/` folder |
| App settings | Webview `localStorage`: theme (`voltengine-theme`), IEC/IEEE symbols (`voltengine-symbols`), optional API token (`voltengine-api-token`) |
| Logs | `%LOCALAPPDATA%\org.voltengine.app\logs` (Windows) |
| Optional ANDES runtime | `%USERPROFILE%\.voltengine\andes-runtime` |

The app is local-first: files are only written where you save/export them.
The optional AI panel sends prompts only to the LLM provider **you**
configure (bring-your-own-key), never to the project.

## 6. Uninstall

Windows **Settings → Apps → VoltEngine → Uninstall** (or the Start-menu
uninstaller). The uninstaller removes the app and bundled sidecar. Your
project files are yours and stay where you saved them; if you installed
the optional ANDES runtime, remove `%USERPROFILE%\.voltengine\andes-runtime`
manually if you no longer need it.

## 7. First five minutes

1. **File → Open** → `docs/sample-projects/residential-lv.json`, or load a
   benchmark (IEEE 9/14/30/33) from the Home/benchmarks controls.
2. Press **F5** (load flow) and **F6** (short circuit); watch bus voltages
   and branch loadings appear on the canvas.
3. Click any element to edit it in the inspector; **Ctrl+Z / Ctrl+Y** undo/redo.
4. Open **Ctrl+K** (command palette) and type *export* to find SLD, BOM and
   report exports.
5. Read the per-sample notes in
   [sample-projects/README.md](sample-projects/README.md) — each sample
   lists the studies worth trying on it.
