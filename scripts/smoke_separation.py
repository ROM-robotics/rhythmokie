"""Real Demucs smoke test with a synthetic stereo input; downloads weights if needed."""

import os
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from rhythmokie.engine.pipeline import run

with tempfile.TemporaryDirectory(prefix="rhythmokie-smoke-") as temporary:
    root = Path(temporary)
    # Keep downloaded weights in the regular PyTorch cache unless explicitly overridden.
    print("Model cache:", os.environ.get("TORCH_HOME", "default PyTorch cache"))
    sr = 44100
    time = np.arange(sr * 2) / sr
    audio = 0.1 * np.sin(2 * np.pi * 220 * time) + 0.05 * np.sin(2 * np.pi * 330 * time)
    source = root / "input.wav"
    sf.write(source, np.column_stack((audio, audio)), sr)
    for action in ("no_vocals", "rhythm", "no_rhythm", "analyze"):
        result = run(source, root / "output", root / "cache", action, device="cpu", report=print)
        info = sf.info(result["audio"])
        assert info.frames == len(time), info
        assert info.channels == 2 and info.samplerate == sr, info
        assert np.isfinite(sf.read(result["audio"])[0]).all()
        print(action, "OK", result.get("analysis", {}).get("key", ""))
print("Real model smoke test passed.")
