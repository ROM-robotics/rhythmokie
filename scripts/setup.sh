#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
if ! command -v ffmpeg >/dev/null 2>&1; then
    echo 'FFmpeg is required. Install it with: sudo apt install ffmpeg'
    exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
    echo 'curl is required for verified UVR model downloads. Install it with: sudo apt install curl'
    exit 1
fi
python_bin="${RHYTHMOKIE_PYTHON:-python3.11}"
if ! command -v "$python_bin" >/dev/null 2>&1; then
    echo 'Python 3.11 is required. Install it or set RHYTHMOKIE_PYTHON to a Python 3.11+ executable.'
    exit 1
fi
"$python_bin" -m venv .venv
if ! .venv/bin/python -c 'import sys; raise SystemExit(not ((3, 11) <= sys.version_info[:2] < (3, 13)))'; then
    echo 'Rhythmokie requires Python 3.11 or 3.12 for UVR6. Install Python 3.11 and create the environment with: python3.11 -m venv .venv'
    exit 1
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python .rom_docker/install_torch.py --cache .cache/torch-cuda-wheels
.venv/bin/python -m pip install -e '.[separation,dev]'
echo 'Ready. Run: source .venv/bin/activate && rhythmokie'
