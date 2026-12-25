#!/usr/bin/env bash
# Sidecar build for macOS/Linux — mirrors scripts/build-sidecar.ps1.
# Usage: build-sidecar.sh [--skip-smoke]   (venv assumed at <repo>/.venv)
set -euo pipefail

SKIP_SMOKE=0
[ "${1:-}" = "--skip-smoke" ] && SKIP_SMOKE=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP_DIR="$(dirname "$SCRIPT_DIR")"
REPO_ROOT="$(dirname "$(dirname "$DESKTOP_DIR")")"
VENV_PY="$REPO_ROOT/.venv/bin/python"
PYINSTALLER="$REPO_ROOT/.venv/bin/pyinstaller"
ENTRY="$DESKTOP_DIR/sidecar/entry.py"
WORK_DIR="$DESKTOP_DIR/sidecar/build"
DIST_DIR="$DESKTOP_DIR/sidecar/dist"
SIDECAR_DIST_DIR="$DESKTOP_DIR/src-tauri/sidecar-dist"
OUTPUT_FOLDER="$SIDECAR_DIST_DIR/voltengine-api"

if [ ! -x "$PYINSTALLER" ]; then
  echo "PyInstaller not found at $PYINSTALLER. Install it with: $VENV_PY -m pip install pyinstaller" >&2
  exit 1
fi

TARGET_TRIPLE="$(rustc -vV | sed -n 's/^host: //p' | head -n1)"
[ -n "$TARGET_TRIPLE" ] || { echo "Could not parse host target triple from rustc -vV." >&2; exit 1; }
EXT=""
case "$TARGET_TRIPLE" in *windows*) EXT=".exe" ;; esac
OUTPUT_BINARY="$OUTPUT_FOLDER/voltengine-api$EXT"

mkdir -p "$WORK_DIR" "$DIST_DIR" "$SIDECAR_DIST_DIR"
rm -rf "$OUTPUT_FOLDER"

echo "Building onedir sidecar with PyInstaller for $TARGET_TRIPLE..."
"$PYINSTALLER" \
  --noconfirm --clean --onedir --name voltengine-api \
  --distpath "$SIDECAR_DIST_DIR" --workpath "$WORK_DIR" --specpath "$WORK_DIR" \
  --paths "$REPO_ROOT/core/src" \
  --copy-metadata pandapower \
  --collect-data pandapower \
  --add-data "$REPO_ROOT/core/src/voltengine/locales/*.json:voltengine/locales" \
  --collect-submodules voltengine \
  --collect-submodules jinja2 \
  --collect-submodules xhtml2pdf \
  --collect-submodules reportlab \
  --hidden-import jinja2.ext --hidden-import markupsafe \
  --hidden-import uvicorn.logging --hidden-import uvicorn.loops \
  --hidden-import uvicorn.loops.auto --hidden-import uvicorn.loops.asyncio \
  --hidden-import uvicorn.protocols --hidden-import uvicorn.protocols.http \
  --hidden-import uvicorn.protocols.http.auto --hidden-import uvicorn.protocols.http.h11_impl \
  --hidden-import uvicorn.protocols.http.httptools_impl \
  --hidden-import uvicorn.protocols.websockets --hidden-import uvicorn.protocols.websockets.auto \
  --hidden-import uvicorn.lifespan --hidden-import uvicorn.lifespan.on \
  --exclude-module matplotlib --exclude-module IPython \
  --exclude-module tkinter --exclude-module _tkinter \
  --exclude-module pytest --exclude-module _pytest \
  --exclude-module pypsa --exclude-module linopy --exclude-module andes \
  --exclude-module geopandas --exclude-module plotly \
  --exclude-module pydeck --exclude-module seaborn \
  --exclude-module polars --exclude-module _polars_runtime_32 \
  --exclude-module pyarrow --exclude-module netCDF4 \
  --exclude-module cftime --exclude-module xarray \
  --exclude-module dask --exclude-module pyproj \
  --exclude-module shapely --exclude-module ipywidgets \
  --exclude-module narwhals --exclude-module pyogrio \
  --collect-binaries opendssdirect \
  "$ENTRY"

[ -f "$OUTPUT_BINARY" ] || { echo "Expected PyInstaller output not found: $OUTPUT_BINARY" >&2; exit 1; }
chmod +x "$OUTPUT_BINARY"

# Bundle the VoltEngine core wheel so the frozen app can pip-install it into
# the external ANDES runtime (solvers/andes_runtime.find_core_wheel).
WHEEL_DIR="$WORK_DIR/wheel"
mkdir -p "$WHEEL_DIR"
echo "Building VoltEngine core wheel for the ANDES runtime installer..."
"$VENV_PY" -m pip wheel "$REPO_ROOT/core" --no-deps --wheel-dir "$WHEEL_DIR"
WHEEL="$(ls -t "$WHEEL_DIR"/voltengine-*.whl 2>/dev/null | head -n 1)"
[ -n "$WHEEL" ] || { echo "Core wheel not found in $WHEEL_DIR" >&2; exit 1; }
mkdir -p "$OUTPUT_FOLDER/_internal"
cp "$WHEEL" "$OUTPUT_FOLDER/_internal/voltengine-core.whl"
echo "Bundled core wheel: $(basename "$WHEEL")"
echo "Sidecar folder written to $OUTPUT_FOLDER ($OUTPUT_BINARY)"

if [ "$SKIP_SMOKE" = "1" ]; then exit 0; fi

echo "Running sidecar smoke test on port 8799..."
export VOLTENGINE_PORT=8799
export VOLTENGINE_STANDARDS="$REPO_ROOT/standards"
"$OUTPUT_BINARY" >"$WORK_DIR/smoke-stdout.log" 2>"$WORK_DIR/smoke-stderr.log" &
PID=$!
trap 'kill -9 $PID 2>/dev/null || true' EXIT

HEALTHY=0
for _ in $(seq 1 120); do
  if ! kill -0 "$PID" 2>/dev/null; then
    echo "Sidecar exited prematurely." >&2
    cat "$WORK_DIR/smoke-stdout.log" "$WORK_DIR/smoke-stderr.log" >&2 || true
    exit 1
  fi
  if "$VENV_PY" -c "import urllib.request,json; d=json.load(urllib.request.urlopen('http://127.0.0.1:8799/health', timeout=2)); assert d['status']=='ok'" 2>/dev/null; then
    HEALTHY=1; break
  fi
  sleep 0.5
done
[ "$HEALTHY" = "1" ] || { echo "Sidecar failed to become healthy within 60s." >&2; cat "$WORK_DIR/smoke-stderr.log" >&2 || true; exit 1; }
echo "Health check OK"

"$VENV_PY" - "$REPO_ROOT" <<'PY'
import json, sys, urllib.request
root = sys.argv[1]
grid = json.load(open(f"{root}/examples/factory_substation.volt.json"))
body = json.dumps({"grid": grid, "pack_id": "pack-iec-global"}).encode()
req = urllib.request.Request("http://127.0.0.1:8799/studies/load-flow", data=body,
                             headers={"Content-Type": "application/json"}, method="POST")
res = json.load(urllib.request.urlopen(req, timeout=30))
assert res["converged"], f"load flow did not converge: {res}"
print("Load flow smoke test OK: converged=True")
for name in ("ieee9", "ieee14", "ieee30", "ieee33bw"):
    bench = json.load(urllib.request.urlopen(f"http://127.0.0.1:8799/benchmarks/{name}", timeout=30))
    assert bench["buses"], f"benchmark {name} returned no buses"
    print(f"Benchmark smoke test OK: {name} ({len(bench['buses'])} buses)")
PY
echo "ALL SMOKE PASS"
