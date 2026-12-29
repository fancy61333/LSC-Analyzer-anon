#!/usr/bin/env bash
# -----------------------------------------------------------------------------
# LSC Analyzer - macOS build script
#
# PyInstaller cannot cross-compile: a macOS build must be produced ON a Mac.
# Run this from the project root (the folder containing this file):
#
#   chmod +x build_macos.sh
#   ./build_macos.sh              # private build: carries the inventory
#   ./build_macos.sh --public     # the distributable build: carries neither the
#                                 # inventory nor the reference corpus
#
# Output : dist/LSC-Analyzer.app
#          dist/LSC-Analyzer-macOS-v1.0.0-arm64.zip          (private)
#          dist/LSC-Analyzer-macOS-v1.0.0-arm64-public.zip   (public)
#
# No Mac to hand? ci/build-macos.yml builds the same thing on GitHub's own
# macOS runner (arm64, public profile). It has to be copied into
# .github/workflows/ first, then start it from the Actions tab and download the
# artifact. Only this script can produce a private build, because only a
# machine that already holds the inventory can embed one.
#
# Note   : the graded character inventory data/char_inventory.csv is NOT in the
#          repository (it is embedded, not published). Obtain it before a
#          private build, or build with --public. See tools/pack_inventory.py.
# -----------------------------------------------------------------------------
set -euo pipefail

VERSION="v1.0.0"
ARCH="$(uname -m)"          # arm64 on Apple Silicon, x86_64 on an Intel Mac
SUFFIX=""
PUBLIC=0
if [[ "${1:-}" == "--public" ]]; then PUBLIC=1; SUFFIX="-public"; fi
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "==> Creating virtual environment..."
    python3 -m venv .venv
fi
source .venv/bin/activate

echo "==> Installing build dependencies..."
python -m pip install --upgrade pip
python -m pip install PySide6 PyInstaller

echo "==> Staging data files..."
if [ "$PUBLIC" -eq 1 ]; then
    python tools/pack_inventory.py --public
else
    python tools/pack_inventory.py
fi

# --add-data "core:core" copies the whole directory, stale .pyc files included.
# A .pyc left over from before the rename still carries the former metric name
# in its file name and in its docstrings, and it ships inside the bundle where
# no amount of source-cleaning reaches it.
echo "==> Clearing bytecode caches..."
find . -name __pycache__ -type d -not -path "./.venv/*" -prune -exec rm -rf {} +
find . -name "*.pyc" -not -path "./.venv/*" -delete

echo "==> Building .app bundle..."
python -m PyInstaller --noconfirm --clean --windowed \
    --name "LSC-Analyzer" \
    --add-data "build_data:data" \
    --add-data "core:core" \
    --hidden-import "lsc" \
    --distpath "dist" \
    --workpath "build" \
    --specpath "." \
    "gui/app.py"

echo "==> Self-checking the bundle..."
"dist/LSC-Analyzer.app/Contents/MacOS/LSC-Analyzer" --selftest
cat "${TMPDIR:-/tmp}/lsc_selftest.txt"

echo "==> Packaging zip..."
cd dist
ditto -c -k --keepParent "LSC-Analyzer.app" "../LSC-Analyzer-macOS-${VERSION}-${ARCH}${SUFFIX}.zip.tmp"
mv "../LSC-Analyzer-macOS-${VERSION}-${ARCH}${SUFFIX}.zip.tmp" "../LSC-Analyzer-macOS-${VERSION}-${ARCH}${SUFFIX}.zip"
cd ..

echo
echo "Done: LSC-Analyzer-macOS-${VERSION}-${ARCH}${SUFFIX}.zip"
echo
echo "Because the .app is not notarised, macOS Gatekeeper will block the first"
echo "launch. Whoever downloads it should run once:"
echo
echo "    xattr -dr com.apple.quarantine LSC-Analyzer.app"
echo
