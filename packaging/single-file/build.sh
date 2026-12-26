#!/usr/bin/env bash
# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
# Build the single-file vibey (ADR-0019 step 2; sub-doctrine 2.b) from the wheel PyPI gets.
# Usage: packaging/single-file/build.sh OUTPUT_PATH   (PYTHON_VERSION picks the interpreter)
set -euo pipefail
out=${1:?usage: packaging/single-file/build.sh OUTPUT_PATH}
case "$out" in /*) ;; *) out="$PWD/$out" ;; esac
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$root"
uv build --wheel --out-dir "$work/wheel"
uv venv --python "${PYTHON_VERSION:-3.12}" "$work/venv"
python="$work/venv/bin/python"
uv pip install --python "$python" "$work"/wheel/*.whl "pyinstaller>=6.10,<7"
"$python" -m PyInstaller --version
"$python" -m PyInstaller --noconfirm --clean \
  --distpath "$work/dist" --workpath "$work/build" \
  packaging/single-file/vibey.spec
mkdir -p "$(dirname "$out")"
cp "$work/dist/vibey" "$out"
chmod +x "$out"
echo "built $out"
