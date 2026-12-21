#!/usr/bin/env bash
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
if ! command -v ffmpeg >/dev/null 2>&1; then
    echo 'FFmpeg is required. Install it with: sudo apt install ffmpeg'
    exit 1
fi
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install torch==2.5.1 torchaudio==2.5.1 \
    --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -e '.[separation,dev]'
echo 'Ready. Run: source .venv/bin/activate && rhythmokie'
